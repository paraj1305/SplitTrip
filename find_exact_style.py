import json
with open(r'C:\Users\Paraj\.gemini\antigravity-ide\brain\fe3e7c64-9701-458e-b439-d839c9c9c20e\.system_generated\logs\transcript_full.jsonl', 'r', encoding='utf-8') as f:
    for line in f:
        try:
            data = json.loads(line)
            content = data.get('content', '')
            if content and '.stat-card { border-radius: 24px;' in content:
                print('--- MATCH ---')
                print(content[:2000])
                
            if 'tool_calls' in data:
                for tc in data['tool_calls']:
                    args = tc.get('arguments', '')
                    if isinstance(args, str) and '.stat-card { border-radius: 24px;' in args:
                        print('--- TOOL ARG MATCH ---')
                        print(args[:2000])
                    elif isinstance(args, dict):
                        args_str = json.dumps(args)
                        if '.stat-card { border-radius: 24px;' in args_str:
                            print('--- TOOL DICT MATCH ---')
                            print(args_str[:2000])
        except Exception as e:
            pass
