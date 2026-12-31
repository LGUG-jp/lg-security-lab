"""Select checks for the checked-out PR merge or main commit. Never gate the secret scan."""
import json
import os
import subprocess


CATALOG = 'docs/data/catalog.json'
CI = ('.github/workflows/', '.github/scripts/', 'tools/check_publication.py', 'tools/test_publication.py')
PDF = ('tools/training_pdf/', 'docs/training/')


def changed(base, *paths):
    # NUL separators and --no-renames preserve both sides of a move across scopes.
    raw = subprocess.check_output(['git', 'diff', '--no-renames', '--name-only', '-z', base, 'HEAD', '--', *paths])
    return {os.fsdecode(name) for name in raw.split(b'\0') if name}


def training_items(ref):
    data = json.loads(subprocess.check_output(['git', 'show', f'{ref}:{CATALOG}']))
    return [item for item in data['items'] if item['id'].startswith('training-')]


def scope(event, files, base):
    def touches(*prefixes):
        return any(path.startswith(prefixes) for path in files)

    # Verify the whole snapshot before deployment, even if an earlier push failed.
    full = (event == 'workflow_dispatch' or touches(*CI)
            or (event == 'push' and touches('docs/', *PDF)))
    # A quiz or guide release also updates the catalog, but not the PDF inputs.
    pdf = (full or touches(*PDF) or any(p.endswith('.pdf') and p.startswith('docs/') for p in files)
           or (CATALOG in files and training_items(base) != training_items('HEAD')))
    return {
        'links': full or touches('docs/', 'tools/portal/', 'tools/quiz/'),
        'portal': full or touches('docs/assets/', 'docs/data/', 'docs/index.html', 'docs/topics/', 'tools/portal/'),
        'quiz': full or 'LICENSE' in files or touches('docs/quiz/', 'tools/quiz/'),
        'lab': full or touches('lab/'),
        'pdf': pdf,
    }


def deployed_sha():
    # A newer README-only push can supersede an in-flight deployment. Do not lose its site changes.
    def api(path):
        return json.loads(subprocess.check_output(['gh', 'api', f'repos/{os.environ["GITHUB_REPOSITORY"]}/deployments{path}']))

    deployments = api('?environment=github-pages&per_page=1')
    if deployments:
        latest = deployments[0]
        statuses = api(f'/{latest["id"]}/statuses?per_page=1')
        if statuses and statuses[0]['state'] == 'success':
            return latest['sha']
    return None


def main():
    event = os.environ['GITHUB_EVENT_NAME']
    base = os.environ['BASE']
    files = set() if event == 'workflow_dispatch' else changed(base)
    checks = scope(event, files, base)
    if event == 'push' and not checks['pdf'] and os.environ['PAGES_ENABLED'] == 'true':
        deployed = deployed_sha()
        if not deployed or (deployed != base and changed(deployed, 'docs/', *CI, *PDF)):
            checks = dict.fromkeys(checks, True)
    for key, enabled in checks.items():
        print(f'{key}={str(enabled).lower()}')


if __name__ == '__main__':
    main()
