import json
with open(r'C:\Users\Paraj\.gemini\antigravity-ide\brain\fe3e7c64-9701-458e-b439-d839c9c9c20e\.system_generated\logs\transcript_full.jsonl', 'r', encoding='utf-8') as f:
    with open('dashboard_patches.txt', 'w', encoding='utf-8') as out:
        for line in f:
            try:
                data = json.loads(line)
                if 'tool_calls' in data:
                    for tc in data['tool_calls']:
                        if tc['name'] in ['replace_file_content', 'multi_replace_file_content']:
                            if isinstance(tc.get('arguments'), str):
                                args = json.loads(tc['arguments'])
                            else:
                                args = tc.get('arguments', {})
                                
                            file = args.get('TargetFile', '')
                            if 'dashboard.html' in file:
                                out.write(f'--- {tc["name"]} ---\n')
                                if tc['name'] == 'replace_file_content':
                                    out.write(args.get('ReplacementContent', '') + '\n')
                                else:
                                    for chunk in args.get('ReplacementChunks', []):
                                        out.write(chunk.get('ReplacementContent', '') + '\n')
            except Exception as e:
                pass
