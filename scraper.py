import json
import time
import requests
import os
import threading  # <-- New import
from dotenv import load_dotenv
import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageTk, ImageSequence
from io import BytesIO

# --- Configuration ---
load_dotenv()
YOUR_API_KEY = os.getenv("TENOR_API_KEY")

if not YOUR_API_KEY:
    print("CRITICAL ERROR: 'TENOR_API_KEY' not found in .env file.")
    print("Please create a .env file and add: TENOR_API_KEY=YOUR_KEY_HERE")
    exit()

YOUR_CLIENT_KEY = "my_curator_app_v1"
LIMIT = 50

# ==========================================================
# !! NEW: Caching constant !!
CACHE_SIZE = 3
# ==========================================================
# ---------------------

def get_gifs_from_api(api_key, client_key, search_term, limit, pos=None):
    """Calls the Tenor API and returns a list of GIF results and the next 'pos' token."""
    print(f"--- Calling Tenor API for: '{search_term}' ---")
    url = "https://tenor.googleapis.com/v2/search"
    params = {"q": search_term, "key": api_key, "client_key": client_key, "limit": limit}
    if pos:
        params['pos'] = pos
        print(f"--- Requesting next page (pos: {pos}) ---")

    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
        data = response.json()
        results = data.get("results", [])
        next_pos = data.get("next", None)
        if not results:
            print(" -> API returned 0 results.")
            return [], None
        print(f" -> Success! Found {len(results)} items.")
        return results, next_pos
    except requests.RequestException as e:
        print(f"CRITICAL ERROR: API call failed: {e}")
        return None, None

# ==========================================================
# !! This is the main application class !!
# ==========================================================
class GifCuratorApp:
    def __init__(self, root, search_term):
        self.root = root
        self.search_term = search_term
        self.root.title(f"GIF Curator - '{search_term}'")
        self.root.state('zoomed')

        # Data storage
        self.yes_images = []
        self.no_images = []
        self.gif_list = []
        self.current_gif_index = 0
        self.next_pos_token = None

        # Animation attributes
        self.gif_frames = []
        self.animation_job = None
        self.current_frame = 0

        # ==========================================================
        # !! NEW: Caching attributes !!
        self.gif_cache = {}
        self.cache_lock = threading.Lock()
        # ==========================================================

        # --- Create GUI Elements ---
        
        self.gif_label_container = tk.Frame(root)
        self.gif_label_container.pack(pady=10, expand=True)
        self.gif_label = tk.Label(self.gif_label_container, text="Loading...")
        self.gif_label.pack()

        # Frame for buttons
        button_frame = tk.Frame(root)
        button_frame.pack(pady=10)

        # "No" Button
        self.no_button = tk.Button(button_frame, text="❌ No", width=15, command=self.on_no, bg="#FFDDDD", font=("Arial", 12))
        self.no_button.pack(side=tk.LEFT, padx=10)

        # "Yes" Button
        self.yes_button = tk.Button(button_frame, text="✅ Yes", width=15, command=self.on_yes, bg="#DDFFDD", font=("Arial", 12))
        self.yes_button.pack(side=tk.LEFT, padx=10)
        
        # Label to show progress
        self.progress_label = tk.Label(root, text="")
        self.progress_label.pack(pady=5)

        # Handle window close
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        # Start the process
        self.load_next_batch()

    # ==========================================================
    # !! NEW: Caching Functions !!
    # ==========================================================
    def _download_to_cache(self, url):
        """(Runs in a Thread) Downloads a single GIF and stores it in the cache."""
        if url in self.gif_cache: # Check once without lock
            return
        try:
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            gif_data = BytesIO(response.content)
            
            with self.cache_lock:
                self.gif_cache[url] = gif_data # Store the data
            print(f" -> Cached: {url}")
        except Exception as e:
            print(f" -> Cache failed for {url}: {e}")

    def _start_caching_thread(self, url):
        """Starts a new daemon thread to download a GIF."""
        if url in self.gif_cache: # Don't start a thread if already cached
            return
        print(f" -> Caching thread started for: {url}")
        thread = threading.Thread(target=self._download_to_cache, args=(url,), daemon=True)
        thread.start()
        
    def _trigger_next_cache(self):
        """Caches the item 'CACHE_SIZE' ahead of the current one."""
        cache_index = self.current_gif_index + CACHE_SIZE - 1
        
        if cache_index < len(self.gif_list):
            try:
                item_to_cache = self.gif_list[cache_index]
                url_to_cache = item_to_cache['media_formats']['gif']['url']
                self._start_caching_thread(url_to_cache)
            except (KeyError, IndexError):
                pass # Bad item, just ignore
    # ==========================================================

    def load_next_batch(self):
        """Fetches the next batch of GIFs from the API."""
        self.gif_label.config(image=None, text="Loading next batch...")
        self.root.update() 
        
        gif_list, next_pos = get_gifs_from_api(
            YOUR_API_KEY, YOUR_CLIENT_KEY, self.search_term, LIMIT, pos=self.next_pos_token
        )
        
        if not gif_list:
            messagebox.showinfo("Done!", "No more results found.")
            self.on_close()
            return
            
        self.gif_list = gif_list
        self.next_pos_token = next_pos
        self.current_gif_index = 0
        
        # !! NEW: Prime the cache with the first few items !!
        for i in range(min(CACHE_SIZE, len(self.gif_list))):
            try:
                url = self.gif_list[i]['media_formats']['gif']['url']
                self._start_caching_thread(url)
            except KeyError:
                pass # Bad item
                
        self.display_current_gif()

    def display_current_gif(self):
        """Downloads (or gets from cache), processes, and displays the current GIF."""
        
        if self.animation_job:
            self.root.after_cancel(self.animation_job)
            self.animation_job = None
        
        self.gif_frames = []
        
        # Destroy/recreate label to prevent image reference errors
        self.gif_label.destroy()
        self.gif_label = tk.Label(self.gif_label_container, text="Loading...")
        self.gif_label.pack()
        self.root.update_idletasks() 
        
        # Check if we're at the end of the current batch
        if self.current_gif_index >= len(self.gif_list):
            if not self.next_pos_token:
                messagebox.showinfo("All Done!", "You have curated all available GIFs for this search.")
                self.on_close()
                return
            if messagebox.askyesno("Next Batch", f"Finished batch. Load next {LIMIT} items?"):
                self.load_next_batch()
            else:
                self.on_close()
            return

        # --- We have a GIF to show ---
        item = self.gif_list[self.current_gif_index]
        self.current_item_data = {
            "src": item['media_formats']['gif']['url'],
            "alt": item.get("content_description", "No description")
        }
        
        img_src = self.current_item_data['src']
        self.progress_label.config(text=f"Item {self.current_gif_index + 1} of {len(self.gif_list)} (Batch)")
        
        try:
            gif_data = None
            
            # ==========================================================
            # !! NEW: Check the cache first !!
            # ==========================================================
            with self.cache_lock:
                if img_src in self.gif_cache:
                    print(f"    USING CACHED: {img_src}")
                    gif_data = self.gif_cache[img_src]
                    # Clean up cache to save memory
                    del self.gif_cache[img_src] 
            
            if gif_data is None:
                # Not in cache, download it now
                print(f"    DOWNLOADING: {img_src}")
                self.gif_label.config(text=f"Downloading...\n{img_src}")
                self.root.update()
                response = requests.get(img_src)
                response.raise_for_status()
                gif_data = BytesIO(response.content)
            # ==========================================================

            # Process with Pillow using the (now guaranteed) gif_data
            with Image.open(gif_data) as img:
                self.gif_frames = []
                for frame in ImageSequence.Iterator(img):
                    self.frame_delay = frame.info.get('duration', 100)
                    photo = ImageTk.PhotoImage(frame.copy())
                    self.gif_frames.append(photo)

            if self.gif_frames:
                self.current_frame = 0
                self.start_animation()
            else:
                self.gif_label.config(image=None, text="Error: Could not load GIF")

        except Exception as e:
            print(f"Error loading GIF: {e}")
            self.gif_label.config(image=None, text=f"Error: Could not load GIF\n{e}")

    def start_animation(self):
        """Starts the recursive animation loop."""
        if not self.gif_frames:
            return
        try:
            frame = self.gif_frames[self.current_frame]
            self.gif_label.config(image=frame, text="")
            self.current_frame = (self.current_frame + 1) % len(self.gif_frames)
            self.animation_job = self.root.after(self.frame_delay, self.start_animation)
        except Exception:
            pass

    def stop_animation(self):
        """Stops any active animation loop."""
        if self.animation_job:
            self.root.after_cancel(self.animation_job)
            self.animation_job = None

    def on_yes(self):
        """Saves item to 'yes' list and loads next."""
        print(f"YES: {self.current_item_data['src']}")
        self.yes_images.append(self.current_item_data)
        self.current_gif_index += 1
        self._trigger_next_cache() # <-- Trigger cache for next item
        self.display_current_gif()

    def on_no(self):
        """Saves item to 'no' list and loads next."""
        print(f"NO: {self.current_item_data['src']}")
        self.no_images.append(self.current_item_data)
        self.current_gif_index += 1
        self._trigger_next_cache() # <-- Trigger cache for next item
        self.display_current_gif()

    def on_close(self):
        """Saves files and closes the app."""
        print("\n--- Curation Finished ---")
        self.stop_animation()
        
        try:
            with open("yes_images.json", "w", encoding="utf-8") as f:
                json.dump(self.yes_images, f, indent=2, ensure_ascii=False)
            print(f"Successfully saved {len(self.yes_images)} items to 'yes_images.json'")

            with open("no_images.json", "w", encoding="utf-8") as f:
                json.dump(self.no_images, f, indent=2, ensure_ascii=False)
            print(f"Successfully saved {len(self.no_images)} items to 'no_images.json'")
        except Exception as e:
            print(f"Error saving JSON files: {e}")
            
        self.root.destroy()

# --- Main script execution ---
if __name__ == "__main__":
    search_term = ""
    while not search_term:
        search_term = input("Enter the search term for Tenor: ").strip()
        if not search_term:
            print("Search term cannot be empty. Please try again.")

    # Create the main window and start the app
    main_root = tk.Tk()
    app = GifCuratorApp(main_root, search_term)
    main_root.mainloop()