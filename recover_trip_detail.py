import re
import os
import io

src = r"C:\Users\Paraj\AppData\Roaming\Antigravity IDE\User\History\-5d9c1c0d\5mg9.html"
with open(src, 'r', encoding='utf-8') as f:
    content = f.read()

# Fix encoding issues that might have happened in powershell (e.g. unicode bullet)
content = content.replace('-?', '?').replace('?"', '-')

# The auto-formatter split {{ ... }} and {% ... %} across multiple lines.
# We can use a regex to find all {{ ... }} and {% ... %} and replace newlines inside them with spaces.
# Also fix the JS chart tags which might have spaces like { { chart_trip_categories|safe } }
# Wait, the auto formatter might have made it {{ chart_trip_categories | safe }}
# Let's just fix the multiline tags first.

def fix_multiline_tags(match):
    # match.group(0) is the full matched string like {{ \n foo \n }}
    # We replace all newlines with a single space
    return match.group(0).replace('\n', ' ').replace('\r', '')

# Match {{ followed by anything lazily until }}
# Since . doesn't match newlines by default, we use [\s\S]*?
# But wait, earlier my script removed newlines from the JS block because it matched
# {{ chart_trip_categories|safe } }; ... javascript ... {{ chart_trip_daily|safe }}
# So [\s\S]*? is too greedy if there's a }} inside the tag? No, a tag shouldn't have }} inside.
# The reason the script failed earlier was that the auto-formatter put spaces: } }
# Let's fix } } back to }} first.
content = content.replace('} }', '}}').replace('{ {', '{{')

# Now fix multiline tags. We only want to match tags that ACTUALLY contain newlines and valid django syntax.
# Instead of doing a risky re.sub, let's just do it carefully.
fixed_content = re.sub(r'\{\{[\s\S]*?\}\}', fix_multiline_tags, content)
fixed_content = re.sub(r'\{%[\s\S]*?%\}', fix_multiline_tags, fixed_content)

# Fix the specific member_remove URL error we had earlier
fixed_content = fixed_content.replace("{% url 'member_remove' member.pk %}", "{% url 'member_remove' trip.pk member.pk %}")

with open(r"d:\pajju's projects\split\templates\trips\trip_detail.html", 'w', encoding='utf-8') as f:
    f.write(fixed_content)
    
print("Successfully recovered trip_detail.html and fixed tags!")
