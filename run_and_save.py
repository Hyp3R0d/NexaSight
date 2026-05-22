import subprocess
with open("result_vqa.txt", "w", encoding="utf-8") as f:
    subprocess.run(["python", "play_vqa_direct.py"], stdout=f, stderr=subprocess.STDOUT)
