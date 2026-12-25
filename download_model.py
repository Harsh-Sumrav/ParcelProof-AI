from pathlib import Path
from urllib.request import urlopen
import hashlib,shutil

URL='https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf'
SHA='6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e'
if __name__=='__main__':
    path=Path('model.gguf')
    if path.exists():raise SystemExit('model.gguf already exists')
    tmp=path.with_suffix('.part')
    with urlopen(URL,timeout=120) as src,tmp.open('wb') as dst:
        shutil.copyfileobj(src,dst)
    with tmp.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=SHA:
            raise SystemExit('Checksum mismatch')
    tmp.rename(path)
