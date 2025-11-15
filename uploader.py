import json
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException

# --- Configuration ---
INPUT_FILE = "gemini_tagged_images.json"
# ==========================================================
# !! NEW: Add default tags !!
DEFAULT_TAGS = ["to love ru", "anime"]
# ==========================================================
# ---------------------

def load_data(file_path):
    """Loads the tagged JSON data from the file."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        if not data:
            print(f"Error: '{file_path}' is empty.")
            return None
        print(f"Loaded {len(data)} items from '{file_path}'.")
        return data
    except FileNotFoundError:
        print(f"CRITICAL ERROR: Input file '{file_path}' not found.")
        return None
    except json.JSONDecodeError:
        print(f"CRITICAL ERROR: Could not read '{file_path}'. Is it corrupted?")
        return None

# --- Main Script ---
data_to_upload = load_data(INPUT_FILE)
if not data_to_upload:
    exit()

print("Starting the Giphy Uploader...")
driver = webdriver.Firefox()
# Increased timeout for Giphy's slow processing
wait = WebDriverWait(driver, 30) 

try:
    # 1. Manual Login Step
    driver.get("https://giphy.com/")
    print("\n" + "="*50)
    print("🟢 ACTION REQUIRED 🟢")
    print("Please log in to your Giphy account in the browser.")
    input("Press ENTER in this console when you are logged in...")
    print("="*50 + "\n")
    print("Login confirmed. Starting upload loop...")

    # 2. Iterate through each file
    for index, item in enumerate(data_to_upload):
        print(f"\n--- Processing {index + 1} of {len(data_to_upload)} ---")
        
        gif_src = item.get("src")
        tags_string = item.get("tags")
        
        if not gif_src or not tags_string:
            print("  -> WARNING: Item is missing 'src' or 'tags'. Skipping.")
            continue
            
        if "FAILED" in tags_string or "ERROR" in tags_string:
            print(f"  -> WARNING: Item has FAILED tags ('{tags_string}'). Skipping.")
            continue
            
        print(f"  -> URL: {gif_src}")
        
        try:
            # 3. Go to the upload page
            driver.get("https://giphy.com/upload")
            
            # 4. Find the input by type='url'
            url_input = wait.until(
                EC.element_to_be_clickable((By.XPATH, "//input[@type='url']"))
            )
            
            # 5. Just paste the URL. No Keys.ENTER
            url_input.send_keys(gif_src)
            
            print("  -> URL submitted. Waiting for finalize page to load...")
            
            # 6. Wait for the finalize page to load by looking for your specific div
            print("  -> Finding tag fields...")
            wrapper_div = wait.until(
                EC.presence_of_element_located((By.XPATH, "//div[contains(@class, 'Wrapper-sc-tuqcp8')]"))
            )
            
            # 7. Find the tag input and add button *inside* this fresh wrapper div
            tags_input = wrapper_div.find_element(By.TAG_NAME, "input")
            add_button = wrapper_div.find_element(By.TAG_NAME, "button")
            
            # ==========================================================
            # !! NEW: Find and Disable the Upload Button !!
            # Using the class you provided.
            # ==========================================================
            upload_button = None
            try:
                # ==========================================================
                # !! THE FIX: Use a more specific XPath based on your new class string !!
                upload_button_xpath = (
                    "//div[contains(@class, 'GradientButton-sc-o939k5') and "
                    "contains(@class, 'Button-sc-fko3q9') and "
                    "contains(@class, 'Button-sc-o4kshr')]"
                )
                upload_button = driver.find_element(By.XPATH, upload_button_xpath)
                # ==========================================================
                
                # ==========================================================
                # !! MODIFIED: Just disable it, don't make it red. !!
                # ==========================================================
                driver.execute_script("arguments[0].disabled = true; arguments[0].style.opacity = 0.5; arguments[0].style.pointerEvents = 'none';", upload_button)
                print("  -> 'Upload to Giphy' button disabled.")
            except Exception as e:
                print(f"  -> Warning: Could not find or disable upload button. {e}")
            # ==========================================================
            
            print("  -> Adding tags one by one...")
            
            # 8. Inner loop for tags
            gemini_tags = tags_string.split(' ')
            
            # ==========================================================
            # !! NEW: Combine Gemini tags with default tags and remove duplicates !!
            # Use a set for efficient duplicate removal
            combined_tags_set = set(DEFAULT_TAGS)
            for tag in gemini_tags:
                if tag: # Add non-empty tags
                    combined_tags_set.add(tag)
            
            # Convert back to a list
            tags_list = list(combined_tags_set)
            print(f"  -> Combined tags (total {len(tags_list)}): {tags_list}")
            # ==========================================================
            
            # ==========================================================
            # !! Add counter and limit for tags !!
            # ==========================================================
            tags_added_count = 0
            max_tags = 20
            
            for tag in tags_list: # <-- This now iterates over the combined list
                if tags_added_count >= max_tags:
                    print(f"  -> Reached tag limit ({max_tags}). Stopping tag add.")
                    break # Exit the loop
            # ==========================================================
                
                if tag: # Skip any empty strings
                    try:
                        tags_input.send_keys(tag)
                        add_button.click()
                        time.sleep(0.2) # Small pause
                        tags_added_count += 1 # Increment counter
                    except Exception as e:
                        print(f"    - Warniang: Could not add tag '{tag}'. {e}")
            
            print(f"  -> {tags_added_count} tags added.")

            # ==========================================================
            # !! NEW: Re-enable the Upload Button !!
            # ==========================================================
            if upload_button:
                try:
                    # ==========================================================
                    # !! THE FIX: Use style.cssText to inject your working code !!
                    # ==========================================================
                    driver.execute_script(
                        "arguments[0].disabled = false; "
                        "arguments[0].style.opacity = 1; "
                        "arguments[0].style.pointerEvents = 'auto'; "
                        "arguments[0].style.cssText += 'background-image: none !important; background-color: #FF4136 !important;';",
                        upload_button
                    )
                    print("  -> 'Upload to Giphy' button re-enabled and SET TO RED.")
                except Exception as e:
                    print(f"  -> Warning: Could not re-enable upload button. {e}")
            # ==========================================================
            
            # ==========================================================
            # !! NEW: Removed the input() lock !!
            # ==========================================================
            
            print("\n" + "="*50)
            print("🟢 ACTION REQUIRED 🟢")
            print("Tags are filled. Please manually click 'Upload to Giphy'.")
            print("...script is NOW waiting for the success page...")

            # 9. Wait for the *next page* to load by looking for the success element
            # This replaces the input() lock.
            wait.until(
                EC.element_to_be_clickable((By.XPATH, "//div[contains(@class, 'text-giphyCharcoal')]"))
            )
            
            print("  -> Upload complete! Moving to next item.")
            print("="*50 + "\n")
            
        except TimeoutException:
            print("  -> ERROR: Page timed out. The GIF may be too large or Giphy is slow. Skipping.")
        except NoSuchElementException:
            print("  -> ERROR: Could not find an element. Giphy's layout may have changed. Skipping.")
        except Exception as e:
            print(f"  -> ERROR: An unknown error occurred: {e}. Skipping.")

    print("\n--- All items processed! ---")

except Exception as e:
    print(f"An unexpected critical error occurred: {e}")
finally:
    driver.quit()
    print("Script finished. Browser closed.")