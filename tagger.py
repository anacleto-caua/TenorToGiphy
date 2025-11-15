import json
import requests
import google.generativeai as genai
from io import BytesIO
import time
import os
from dotenv import load_dotenv
import tempfile           
import subprocess         
import imageio_ffmpeg     
from PIL import Image     # We need Pillow for the fallback

# --- Configuration ---
load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not GEMINI_API_KEY:
    print("CRITICAL ERROR: 'GEMINI_API_KEY' not found in .env file.")
    print("Please create a .env file and add: GEMINI_API_KEY=YOUR_KEY_HERE")
    exit()

# ==========================================================
# !! Your custom prompt for Gemini !!
# ==========================================================
GEMINI_PROMPT = """Your sole task is to generate tags for any GIF I upload.
Output Format:
A bulleted list only.
All tags must be lowercase.
Do not include any description, title, or introductory sentence (like "Here are your tags:").
Tag Content:
Main Action: What is happening? (e.g., nod, push, eating)
Emotions/Reactions: How do they feel? (e.g., smile, blush, shocked, yell)
Key Appearance: What do they look like? (e.g., pink hair, blonde, pigtails)
Attire: What are they wearing? (e.g., school uniform, black dress)
General Category: What is it? (e.g., anime, anime girl, meme)
"""
# ==========================================================

INPUT_FILE = "yes_images.json" 
OUTPUT_FILE = "gemini_tagged_images.json"
# ---------------------

# Configure the Gemini API
genai.configure(api_key=GEMINI_API_KEY)
gemini_model = genai.GenerativeModel('models/gemini-2.5-flash-preview-09-2025') 
# ==========================================================


# ==========================================================
# !! UPDATED FUNCTION with Fallback Logic !!
# ==========================================================
def get_gemini_tags(gif_src, prompt):
    """
    Downloads a GIF, tries to convert to MP4, and falls back to PNG
    if MP4 conversion fails.
    """
    media_data = None
    mime_type = None
    temp_gif_path = None
    temp_mp4_path = None

    try:
        # 1. Download the GIF (common to both methods)
        response = requests.get(gif_src, timeout=15)
        response.raise_for_status() 
        gif_bytes = response.content
        print(f"  -> Downloaded {len(gif_bytes)} bytes (image/gif).")

    except requests.RequestException as e:
        print(f"  -> ERROR (Download): Failed to download {gif_src}. Reason: {e}")
        return "GIF_DOWNLOAD_FAILED"

    # ==========================================================
    # !! METHOD 1: Try FFMPEG (MP4) first !!
    # ==========================================================
    try:
        print("  -> Attempting FFMPEG (MP4) conversion...")
        ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()

        with tempfile.NamedTemporaryFile(suffix=".gif", delete=False) as temp_gif:
            temp_gif_path = temp_gif.name
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as temp_mp4:
            temp_mp4_path = temp_mp4.name

        with open(temp_gif_path, 'wb') as f_gif:
            f_gif.write(gif_bytes)
        
        command = [
            ffmpeg_exe, '-y', '-i', temp_gif_path,
            '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
            temp_mp4_path
        ]
        
        subprocess.run(
            command, check=True, 
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )

        with open(temp_mp4_path, 'rb') as f_mp4:
            media_data = f_mp4.read()
        mime_type = "video/mp4"
        print("  -> FFMPEG conversion successful.")

    except Exception as ffmpeg_error:
        print(f"  -> WARNING: FFMPEG failed ({ffmpeg_error}).")
        print("  -> Attempting fallback (PNG first frame)...")
        
        # ==========================================================
        # !! METHOD 2: Fallback to PNG (First Frame) !!
        # ==========================================================
        try:
            with Image.open(BytesIO(gif_bytes)) as img:
                img.seek(0) # Go to the first frame
                png_output = BytesIO()
                img.convert("RGBA").save(png_output, format="PNG")
            
            media_data = png_output.getvalue()
            mime_type = "image/png"
            print("  -> PNG fallback successful.")
        
        except Exception as pillow_error:
            print(f"  -> ERROR: PNG fallback also failed. ({pillow_error})")
            return "CONVERSION_FAILED_ALL_METHODS"
    
    finally:
        # Clean up temp files
        if temp_gif_path and os.path.exists(temp_gif_path):
            os.remove(temp_gif_path)
        if temp_mp4_path and os.path.exists(temp_mp4_path):
            os.remove(temp_mp4_path)

    # ==========================================================
    # !! Send to Gemini (if either method worked) !!
    # ==========================================================
    if media_data and mime_type:
        try:
            print(f"  -> Uploading {len(media_data)} bytes ({mime_type}) to Gemini...")
            media_payload = {
                'mime_type': mime_type,
                'data': media_data
            }
            
            request_options = {"timeout": 60} # 60 seconds
            
            api_response = gemini_model.generate_content(
                [prompt, media_payload],
                request_options=request_options
            )
            
            # Receive the response
            raw_tags_text = api_response.text.strip()
            
            # Turn into a string separated by spaces
            tags_list = []
            for line in raw_tags_text.split('\n'):
                cleaned_tag = line.strip().lstrip('*- ')
                if cleaned_tag:
                    tags_list.append(cleaned_tag)
            
            final_tag_string = " ".join(tags_list)
            
            return final_tag_string
            
        except Exception as gemini_error:
            print(f"  -> ERROR (Gemini): API call failed. Reason: {gemini_error}")
            return "GEMINI_API_FAILED"
    else:
        return "UNKNOWN_CONVERSION_ERROR"


# --- Main Script ---
print(f"Starting Gemini Tagger...")
final_tagged_list = []

try:
    with open(INPUT_FILE, 'r', encoding='utf-8') as f:
        images_to_tag = json.load(f)
except FileNotFoundError:
    print(f"ERROR: Input file '{INPUT_FILE}' not found.")
    print("Please run the first (curation) script to create it.")
    exit()
except json.JSONDecodeError:
    print(f"ERROR: Could not read '{INPUT_FILE}'. Is it empty or corrupted?")
    exit()

if not images_to_tag:
    print("Input file is empty. Nothing to tag.")
    exit()

total_images = len(images_to_tag)
print(f"Found {total_images} images to tag in '{INPUT_FILE}'.")

for index, item in enumerate(images_to_tag):
    print(f"\n--- Processing {index + 1} of {total_images} ---")
    
    gif_src = item.get("src")
    
    if not gif_src:
        print("  -> WARNING: Item is missing 'src'. Skipping.")
        continue
        
    print(f"  Tagging: {gif_src}")
    
    tags_string = get_gemini_tags(gif_src, GEMINI_PROMPT)
    
    print(f"  -> Gemini Tags: {tags_string}")
    
    final_tagged_list.append({
        "src": gif_src, # Save the original GIF link
        "tags": tags_string
    })
    
    # Be nice to the API
    time.sleep(1.5) 

# --- Finished ---
print("\n--- Tagging Finished ---")

try:
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(final_tagged_list, f, indent=2, ensure_ascii=False)
    print(f"Successfully saved {len(final_tagged_list)} tagged items to '{OUTPUT_FILE}'")
except Exception as e:
    print(f"Error saving JSON files: {e}")