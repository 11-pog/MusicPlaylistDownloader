from enum import Enum

import yt_dlp
from yt_dlp.utils import DownloadError
import os, json

class FileFormat(Enum):
    mp4_video = 0
    mp3_audio = 1

DOWNLOADER_PATH = os.path.dirname(os.path.abspath(__file__))

PLAYLIST_LINK = ""
FILE_FORMAT = FileFormat.mp3_audio

CACHE_PATH = os.path.join(DOWNLOADER_PATH, "entries.json")
DOWNLOAD_PATH = os.path.dirname(DOWNLOADER_PATH)

WINDOWS_MODE = False # Just switch to linux already bro


class JsonData:
    def __init__(self, data_file_path: str):
        self.data_file_path = data_file_path
        
        self.data = {}
    
    def _check_file(self):
        if not os.path.exists(self.data_file_path):
            self._init_file()
    
    def _init_file(self):
        dirs = os.path.dirname(self.data_file_path)
        if dirs:
            os.makedirs(dirs, exist_ok=True)
        with open(self.data_file_path, 'w') as f:
            json.dump({}, f)
    
    def dump(self):
        self._check_file()
        with open(self.data_file_path, 'w') as file:
            file.seek(0)
            json.dump(self.data, file, indent=4)
            file.truncate()
    
    def retrieve(self):
        self._check_file()
        with open(self.data_file_path, 'r') as file:
            self.data = json.load(file)
    
    def add_and_dump(self, key, value):
        self.data[key] = value
        self.dump()
    
    def remove_key_and_dump(self, key):
        data = self.data.pop(key, None)
        self.dump()
        return data


base_ytdl_options = {
    'outtmpl': os.path.join(
        DOWNLOAD_PATH,
        '%(title)s.%(ext)s'
    ),
    'noplaylist': True,
    'nocheckcertificate': True,
    'ignoreerrors': True,
    'logtostderr': False,
    'quiet': False,
    'no_warnings': True,
    'default_search': 'auto',
    'source_address': '0.0.0.0',
    'fragment_retries': 5,
    'extract_flat': False,
    'windowsfilenames': WINDOWS_MODE,
}

audio_options = {
    **base_ytdl_options,
    'format': 'bestaudio/best',
    'postprocessors': [{
        'key': 'FFmpegExtractAudio',
        'preferredcodec': 'mp3',
        'preferredquality': '128',
    }]
}
video_options = {
    **base_ytdl_options,
    'format': 'bestvideo+bestaudio/best',
    'merge_output_format': 'mp4',
}

playlist_info_options = {
    'extract_flat': True,
    'quiet': True,
    'noplaylist': False,
    'skip_download': True,
}


ytdl_options = video_options if FILE_FORMAT == FileFormat.mp4_video else audio_options

yt_downloader = yt_dlp.YoutubeDL(ytdl_options)
yt_info_extractor = yt_dlp.YoutubeDL(playlist_info_options)

list = yt_info_extractor.extract_info(PLAYLIST_LINK, download=False)

raw_entries = list.get("entries")
playlist_entries = {
    source.get('id'): {
        'title': source.get('title'),
        'url': source.get('url')
    }
    for source in raw_entries
}

current_entries = JsonData(CACHE_PATH)
current_entries.retrieve()

current_ids = set(current_entries.data.keys())
playlist_ids = set(playlist_entries.keys())

new_ids = playlist_ids - current_ids
removed_ids = current_ids - playlist_ids

removed_entries = {
    video_id: current_entries.data[video_id]
    for video_id in removed_ids
}

for entry_id, entry in removed_entries.items():
    try:
        os.remove(entry['filename'])
    except FileNotFoundError:
        print("File already deleted")
    
    current_entries.remove_key_and_dump(entry_id)


new_entries = {
    video_id: playlist_entries[video_id]
    for video_id in new_ids
}

for entry_id, entry in new_entries.items():
    try:
        download_info = yt_downloader.extract_info(entry['url'], download=True)
    except DownloadError as e:
        print(f"Skipping {entry['url']} due to download error: {e}")
        continue
    except Exception as e:
        print(f"Unexpected error for {entry['url']}: {e}")
        continue
    
    if download_info is None:
        print("Skipping.")
        continue
    
    filename = os.path.basename(
        download_info['requested_downloads'][0]['filepath']
    )
    
    current_entries.add_and_dump(entry_id, {
        'title': entry.get('title'),
        'filename': filename,
        'url': entry.get('url')
    })
