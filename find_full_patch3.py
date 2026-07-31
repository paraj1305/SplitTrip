import json
import sys
with open(r'C:\Users\Paraj\.gemini\antigravity-ide\brain\fe3e7c64-9701-458e-b439-d839c9c9c20e\.system_generated\logs\transcript_full.jsonl', 'r', encoding='utf-8') as f:
    for line in f:
        try:
            data = json.loads(line)
            if 'tool_calls' in data:
                for tc in data['tool_calls']:
                    args = tc.get('arguments', {})
                    args_dict = json.loads(args) if isinstance(args, str) else args
                    
                    args_str = json.dumps(args_dict)
                    if '.stat-card { border-radius: 24px;' in args_str:
                        if 'ReplacementContent' in args_dict:
                            with open('d:\\pajju''s projects\\split\\recovered_dashboard_patch.txt', 'w', encoding='utf-8') as out:
                                out.write(args_dict['ReplacementContent'])
                            print("Wrote replace_file_content patch")
                            sys.exit(0)
                        elif 'ReplacementChunks' in args_dict:
                            with open('d:\\pajju''s projects\\split\\recovered_dashboard_patch.txt', 'w', encoding='utf-8') as out:
                                for chunk in args_dict['ReplacementChunks']:
                                    out.write(chunk.get('ReplacementContent', '') + '\n---\n')
                            print("Wrote multi_replace_file_content chunks")
                            sys.exit(0)
        except Exception as e:
            pass
