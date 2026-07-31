import json
with open(r'C:\Users\Paraj\.gemini\antigravity-ide\brain\fe3e7c64-9701-458e-b439-d839c9c9c20e\.system_generated\logs\transcript_full.jsonl', 'r', encoding='utf-8') as f:
    for line in f:
        try:
            data = json.loads(line)
            if 'tool_calls' in data:
                for tc in data['tool_calls']:
                    if tc['name'] in ['replace_file_content', 'multi_replace_file_content']:
                        args = tc.get('arguments', {})
                        file = args.get('TargetFile', '')
                        if 'dashboard.html' in file or 'trip_detail.html' in file or 'base.html' in file:
                            print(f'--- {tc["name"]} on {file} ---')
                            if tc['name'] == 'replace_file_content':
                                print(f"Start: {args.get('StartLine')} End: {args.get('EndLine')}")
                                print(args.get('ReplacementContent', ''))
                            else:
                                for chunk in args.get('ReplacementChunks', []):
                                    print(f"Start: {chunk.get('StartLine')} End: {chunk.get('EndLine')}")
                                    print(chunk.get('ReplacementContent', ''))
        except Exception as e:
            pass
