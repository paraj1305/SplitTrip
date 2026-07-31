import json
with open(r'C:\Users\Paraj\.gemini\antigravity-ide\brain\fe3e7c64-9701-458e-b439-d839c9c9c20e\.system_generated\logs\transcript_full.jsonl', 'r', encoding='utf-8') as f:
    for line in f:
        try:
            data = json.loads(line)
            if data.get('source') == 'MODEL' and 'dashboard.html' in data.get('content', ''):
                print('---')
                print(data['content'][:500])
        except Exception as e:
            pass
