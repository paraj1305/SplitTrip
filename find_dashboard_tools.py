import json
with open(r'C:\Users\Paraj\.gemini\antigravity-ide\brain\fe3e7c64-9701-458e-b439-d839c9c9c20e\.system_generated\logs\transcript_full.jsonl', 'r', encoding='utf-8') as f:
    for line in f:
        try:
            data = json.loads(line)
            if 'tool_calls' in data:
                for tc in data['tool_calls']:
                    if tc['name'] in ['replace_file_content', 'multi_replace_file_content', 'write_to_file', 'default_api:replace_file_content']:
                        args = tc.get('arguments', {})
                        file = args.get('TargetFile', '')
                        if 'dashboard.html' in file:
                            print(f'--- {tc["name"]} on dashboard.html ---')
                            if 'ReplacementContent' in args:
                                print(args['ReplacementContent'][:200])
                            elif 'ReplacementChunks' in args:
                                for chunk in args['ReplacementChunks']:
                                    print(chunk['ReplacementContent'][:200])
        except Exception as e:
            pass
