import re
import os
import subprocess

def main():
    html_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "..", "Desktop", "projects", "screening", "src", "frontend", "index.html"))
    print(f"Reading: {html_path}")
    
    with open(html_path, 'r', encoding='utf-8') as f:
        html = f.read()
        
    match = re.search(r'<script type="text/babel">(.*?)</script>', html, re.DOTALL)
    if not match:
        print("Error: Could not find script tag in HTML.")
        return
        
    code = match.group(1)
    temp_path = os.path.join(os.path.dirname(__file__), "temp_jsx.jsx")
    with open(temp_path, 'w', encoding='utf-8') as f:
        f.write(code)
        
    print(f"Extracted JSX saved to: {temp_path}")
    
    print("Running esbuild syntax check...")
    res = subprocess.run(
        ["npx", "-y", "esbuild", temp_path],
        shell=True,
        capture_output=True,
        text=True
    )
    print("STDOUT (first 5 lines):")
    lines = (res.stdout or "").split("\n")
    for l in lines[:5]:
        print(l)
    print("STDERR:")
    print(res.stderr)

if __name__ == "__main__":
    main()
