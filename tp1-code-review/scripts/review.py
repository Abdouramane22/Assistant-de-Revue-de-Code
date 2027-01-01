"""Bot de revue de code : analyse les lignes ajoutées d'une PR et commente le résultat."""
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

MARKER = "<!-- ai-code-review -->"
MAX_CHARS = 20_000  # limite d'envoi au LLM
API_URL = os.getenv("LLM_URL") or "https://api.groq.com/openai/v1/chat/completions"
MODEL = os.getenv("LLM_MODEL") or "openai/gpt-oss-120b"
HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
SECRET = re.compile(
    r"""(?i)((?:password|passwd|secret|token|api_?key)\w*\s*=\s*)(["'])[^"']+\2""")
ICONS = {"critique": "🔴", "majeur": "🟠", "mineur": "🟡"}


def get_diff(base, head):
    """Diff entre l'ancêtre commun et la tête de la PR, fichiers Python seulement."""
    cmd = ["git", "diff", "--unified=3", "--no-color", "--diff-filter=AMR",
           f"{base}...{head}", "--", "*.py"]
    return subprocess.run(cmd, capture_output=True, text=True, check=True,
                          encoding="utf-8", errors="replace").stdout


def parse_diff(diff):
    """Retourne {fichier: [(numéro, signe, code)]} avec les numéros du nouveau fichier."""
    files, path, number, in_hunk = {}, None, 0, False
    for line in diff.splitlines():
        if line.startswith("diff --git"):
            path, in_hunk = None, False
        elif not in_hunk and line.startswith("+++ b/"):
            path = line[6:].rstrip("\t")
            files[path] = []
        elif match := HUNK.match(line):
            number, in_hunk = int(match.group(1)), True
        elif in_hunk and path and line[:1] in ("+", " "):
            files[path].append((number, line[0], line[1:]))
            number += 1
    return files


def changed_lines(files):
    return {path: {n for n, sign, _ in rows if sign == "+"}
            for path, rows in files.items()}


def format_for_llm(files):
    """Un bloc par fichier ; les blocs trop volumineux sont signalés, pas tronqués."""
    blocks, skipped, size = [], [], 0
    mask = r"\1\2***\2"
    for path, rows in files.items():
        if not any(sign == "+" for _, sign, _ in rows):
            continue
        body = "\n".join(
            f"{n:>5} {sign} {SECRET.sub(mask, code)}" for n, sign, code in rows)
        block = f"### FICHIER: {path}\n{body}"
        if size + len(block) > MAX_CHARS:
            skipped.append(path)
        else:
            blocks.append(block)
            size += len(block)
    return "\n\n".join(blocks), skipped


def static_checks(changed):
    """flake8 + pep8-naming, filtrés sur les lignes modifiées."""
    paths = [p for p in changed if Path(p).is_file()]
    if not paths:
        return []
    run = subprocess.run(
        [sys.executable, "-m", "flake8", "--max-line-length=99",
         "--format=%(path)s\t%(row)d\t%(code)s\t%(text)s", *paths],
        capture_output=True, text=True)
    if run.returncode not in (0, 1):
        raise RuntimeError(f"flake8 a échoué : {run.stderr}")
    findings = []
    for line in run.stdout.splitlines():
        path, row, code, text = line.split("\t", 3)
        path = path.removeprefix("./")
        if int(row) in changed.get(path, set()):
            findings.append({
                "fichier": path, "ligne": int(row), "severite": "mineur",
                "categorie": "PEP8", "probleme": f"{code} {text}", "suggestion": ""})
    return findings


def http_json(url, payload, headers, method="POST"):
    data = None if payload is None else json.dumps(payload).encode()
    request = urllib.request.Request(url, data=data, method=method, headers={
        "Content-Type": "application/json", "User-Agent": "ai-code-review", **headers})
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.load(response)


def ask_llm(code):
    prompt = Path(__file__).with_name("prompt.txt").read_text(encoding="utf-8")
    payload = {
        "model": MODEL,
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "system", "content": prompt},
                     {"role": "user", "content": f"<diff>\n{code}\n</diff>"}],
    }
    key = os.getenv("LLM_API_KEY", "")
    answer = http_json(API_URL, payload, {"Authorization": f"Bearer {key}"})
    return json.loads(answer["choices"][0]["message"]["content"])


def validate(result, changed):
    """Écarte les remarques mal formées ou hors des lignes modifiées."""
    valid = []
    for item in result.get("remarques", []):
        if not isinstance(item, dict):
            continue
        if item.get("ligne") in changed.get(item.get("fichier"), set()):
            valid.append(item)
    return valid


def cell(value):
    text = str(value or "—").replace("\n", " ").replace("|", "\\|")
    return text.replace("<", "&lt;").replace("@", "@\u200b")


def build_report(summary, findings, skipped):
    lines = [MARKER, "## 🤖 Revue de code automatisée", "", cell(summary), ""]
    if findings:
        order = list(ICONS)
        findings.sort(key=lambda f: order.index(f.get("severite"))
                      if f.get("severite") in order else len(order))
        lines += ["| Sévérité | Emplacement | Catégorie | Problème | Suggestion |",
                  "|---|---|---|---|---|"]
        for f in findings:
            severity = f.get("severite")
            lines.append(
                f"| {ICONS.get(severity, '⚪')} {cell(severity)} "
                f"| {cell(f['fichier'])}:{f['ligne']} | {cell(f.get('categorie'))} "
                f"| {cell(f.get('probleme'))} | {cell(f.get('suggestion'))} |")
    else:
        lines.append("✅ Aucun problème détecté sur les lignes modifiées.")
    if skipped:
        lines += ["", "⚠️ Non analysés par l'IA (diff trop volumineux) : "
                  + ", ".join(map(cell, skipped))]
    lines += ["", "_Avis généré automatiquement : à vérifier par un humain._"]
    return "\n".join(lines)


def post_comment(body):
    """Crée le commentaire, ou met à jour celui du bot s'il existe déjà."""
    repo, pr = os.environ["GITHUB_REPOSITORY"], os.environ["PR_NUMBER"]
    headers = {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
               "Accept": "application/vnd.github+json"}
    api = f"https://api.github.com/repos/{repo}/issues"
    page = 1
    while comments := http_json(f"{api}/{pr}/comments?per_page=100&page={page}",
                                None, headers, "GET"):
        for comment in comments:
            if (comment["user"]["login"] == "github-actions[bot]"
                    and (comment["body"] or "").startswith(MARKER)):
                http_json(f"{api}/comments/{comment['id']}", {"body": body},
                          headers, "PATCH")
                return
        page += 1
    http_json(f"{api}/{pr}/comments", {"body": body}, headers)


def main():
    base = os.getenv("BASE_SHA") or "main"
    head = os.getenv("HEAD_SHA") or "HEAD"
    files = parse_diff(get_diff(base, head))
    changed = changed_lines(files)
    code, skipped = format_for_llm(files)
    findings = static_checks(changed)
    summary = "Aucune ligne Python à analyser."
    if code:
        try:
            result = ask_llm(code)
            summary = result.get("resume", "")
            findings += validate(result, changed)
        except (OSError, ValueError, KeyError, AttributeError) as error:
            print(f"Erreur LLM : {error}", file=sys.stderr)
            summary = "Analyse IA indisponible : seuls les contrôles statiques figurent ici."
    report = build_report(summary, findings, skipped)
    if os.getenv("GITHUB_TOKEN") and os.getenv("PR_NUMBER"):
        post_comment(report)
    else:
        print(report)


if __name__ == "__main__":
    main()
