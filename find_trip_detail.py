import json
import sys
with open(r'C:\Users\Paraj\.gemini\antigravity-ide\brain\fe3e7c64-9701-458e-b439-d839c9c9c20e\.system_generated\logs\transcript_full.jsonl', 'r', encoding='utf-8') as f:
    for line in f:
        try:
            data = json.loads(line)
            content = data.get('content', '')
            if content and 'replace_file_content' in content and 'trip_detail.html' in content:
                print('--- MATCH ---')
                print(content[:2000])
        except Exception as e:
            pass
