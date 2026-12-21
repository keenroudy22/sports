"""Keep browser assets keyed to their bytes, not a hand-maintained number."""
import argparse
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / 'site'
BUNDLES = (('MORE_ASSET', 'app-more.js'), ('PLAYER_ASSET', 'app-player.js'), ('GAMES_ASSET', 'app-games.js'), ('FOOTBALL_GAME_ASSET', 'app-football-game.js'), ('KVB_ASSET', 'app-kvb.js'), ('COPY_ASSET', 'app-copy.js'), ('TICKER_ASSET', 'app-ticker.js'), ('RESEARCH_CSS', 'research.css'))


def fingerprint(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:12]


def declaration(constant, name):
    return re.compile(rf"const {constant} = '{re.escape(name)}\?v=[^']+';")


def expected(site=SITE, constant='MORE_ASSET', name='app-more.js'):
    site = Path(site)
    return f"const {constant} = '{name}?v=sha256-{fingerprint(site / name)}';"


def sync(site=SITE, check=False):
    """Rewrite every stale declaration; return the names of the bundles whose version changed."""
    site = Path(site)
    app = site / 'app.js'
    source = app.read_text(encoding='utf-8')
    changed = []
    for constant, name in BUNDLES:
        if not (site / name).is_file():
            continue
        pattern = declaration(constant, name)
        wanted = expected(site, constant, name)
        matches = pattern.findall(source)
        if len(matches) != 1:
            raise ValueError(f'{app}: expected one {constant} declaration, found {len(matches)}')
        if matches[0] == wanted:
            continue
        if check:
            raise ValueError(f'{app}: {name} content fingerprint is stale')
        source = pattern.sub(wanted, source)
        changed.append(name)
    if changed:
        app.write_text(source, encoding='utf-8', newline='\n')
    index = site / 'index.html'
    if index.is_file():
        html = index.read_text(encoding='utf-8')
        # Every eager browser module is an API boundary. A new app.js calling a
        # cached helper can otherwise leave the whole shell on "Loading".
        for name, attribute in (('app.js', 'src'), ('core.js', 'src'), ('live.js', 'src'),
                                ('personal.js', 'src'), ('app.css', 'href')):
            asset=site/name
            if not asset.is_file():continue
            pattern = re.compile(re.escape(attribute)+r'="'+re.escape(name)+r'\?v=[^"]+"')
            wanted = f'{attribute}="{name}?v=sha256-{fingerprint(asset)}"'
            matches = pattern.findall(html)
            if len(matches) != 1:
                raise ValueError(f'{index}: expected one versioned {name} script')
            if matches[0] != wanted:
                if check:
                    raise ValueError(f'{index}: {name} content fingerprint is stale')
                html=pattern.sub(wanted, html)
                changed.append(name)
        if html != index.read_text(encoding='utf-8'):
            index.write_text(html, encoding='utf-8', newline='\n')

    return changed


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args(argv)
    changed = sync(check=args.check)
    print('lazy bundle fingerprints ' + (f"updated: {', '.join(changed)}" if changed else 'current'))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
