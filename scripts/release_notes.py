"""Build user-visible notes from the verified commit range, including direct pushes."""
import re
import sys

from release_version import bump_for, git


def summary(messages):
    groups = {"不兼容变更": [], "新增功能": [], "问题修复": [], "其他更新": []}
    for message in messages:
        subject = message.split("\n", 1)[0].strip()
        if not subject:
            continue
        bump = bump_for(message)
        section = ("不兼容变更" if bump == 2 else "新增功能" if bump == 1
                   else "问题修复" if re.match(r"^fix(?:\([^()]+\))?:", subject) else "其他更新")
        notes = re.findall(r"^Release-Note:[ \t]*(\S[^\n]*)", message, re.MULTILINE)
        for line in notes or [subject]:
            line = line.strip().replace("@", "＠").replace("<", "&lt;")
            if line not in groups[section]:
                groups[section].append(line)
    sections = ["## 更新摘要"]
    for heading, lines in groups.items():
        if lines:
            sections.append("### " + heading + "\n\n" + "\n".join("- " + s for s in lines[:20]))
            if len(lines) > 20:
                sections.append(f"另有 {len(lines)-20} 项，请查看完整变更。")
    if len(sections) == 1:
        raise ValueError("No release summary for the verified range")
    return "\n\n".join(sections)


if __name__ == "__main__":
    previous, commit = sys.argv[1:]
    span = f"refs/tags/{previous}..{commit}" if previous else commit
    messages = git("log", "--no-merges", "-z", "--format=%B", span).split("\0")
    if not any(messages):
        messages = [git("log", "-1", "--format=%B", commit)]
    print(summary(messages))
