import json
with open(r'C:\Users\Paraj\.gemini\antigravity-ide\brain\fe3e7c64-9701-458e-b439-d839c9c9c20e\.system_generated\logs\transcript_full.jsonl', 'r', encoding='utf-8') as f:
    for line in f:
        try:
            data = json.loads(line)
            if 'tool_calls' in data:
                for tc in data['tool_calls']:
                    if tc['name'] == 'run_command':
                        args = tc.get('arguments', {})
                        cmd = args.get('CommandLine', '')
                        if 're.sub' in cmd or 'def replacer' in cmd:
                            print(cmd)
        except Exception as e:
            pass
