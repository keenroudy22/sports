"""Protect the app shell and report oversized public data without stopping delivery.

The shell is required to start the site, so its reviewed gzip ceiling remains a
hard publish gate. Data payloads are independently fetched and may grow on a
large slate; those breaches are warnings surfaced to desk health, never a reason
to skip card rendering or a deployment.
"""
import gzip
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / 'site'
LIMITS = {
    'shell-gzip': 92 * 1024,
    'lazy-more-gzip': 32 * 1024,
    'lazy-player-gzip': 32 * 1024,
    'lazy-games-gzip': 32 * 1024,
    'lazy-football-game-gzip': 32 * 1024,
    'lazy-kvb-gzip': 16 * 1024,
    'lazy-ticker-gzip': 12 * 1024,
    'lazy-copy-gzip': 8 * 1024,
    'kvb': 32 * 1024,
    'today': 320 * 1024,
    'today-hero': 4 * 1024,
    'lines': 768 * 1024,
    'trend-shard': 2 * 1024 * 1024,
    'cfb-teams': 256 * 1024,
    'cfb-defense': 512 * 1024,
    'vegas': 64 * 1024,
    'nba': 64 * 1024,
    'nba-props': 64 * 1024,
}
SHELL_FILES = ('index.html', 'app.css', 'app.js')
NEAR_FRACTION = .90


def size_warning(name, size, limit):
    if size > limit:
        return f'{name}:{size}>{limit}'
    if size >= int(limit * NEAR_FRACTION):
        return f'{name}:{size}/{limit}:near'
    return None


def check(site=SITE):
    site = Path(site)
    issues, warnings = [], []
    shell = 0
    for name in SHELL_FILES:
        path = site / name
        if not path.is_file():
            issues.append(f'shell:{name}:missing')
        else:
            shell += len(gzip.compress(path.read_bytes(), mtime=0))
    if shell > LIMITS['shell-gzip']:
        issues.append(f'shell-gzip:{shell}>{LIMITS["shell-gzip"]}')
    lazy = {}
    for key, name in (('lazy-more-gzip', 'app-more.js'), ('lazy-player-gzip', 'app-player.js'),
                      ('lazy-games-gzip', 'app-games.js'), ('lazy-football-game-gzip', 'app-football-game.js'),
                      ('lazy-kvb-gzip', 'app-kvb.js'), ('lazy-ticker-gzip', 'app-ticker.js'),
                      ('lazy-copy-gzip', 'app-copy.js')):
        path = site / name
        lazy[key] = 0
        if not path.is_file():
            warnings.append(f'{key}:missing')
        else:
            lazy[key] = len(gzip.compress(path.read_bytes(), mtime=0))
            warning = size_warning(key, lazy[key], LIMITS[key])
            if warning:
                warnings.append(warning)
    files = {
        'today': site / 'data/app/today.json',
        'nba': site / 'data/app/nba.json',
        'nba-props': site / 'data/app/nba-props.json',
        'today-hero': site / 'data/app/today-hero.json',
        'lines-NFL': site / 'data/app/lines-NFL.json',
        'lines-CFB': site / 'data/app/lines-CFB.json',
        'kvb-NFL': site / 'data/app/kvb-NFL.json',
        'kvb-CFB': site / 'data/app/kvb-CFB.json',
        'cfb-teams': site / 'data/app/teams/CFB.json',
        'cfb-defense': site / 'data/app/teams/CFB-defense.json',
        'vegas': site / 'data/app/vegas.json',
    }
    for name, path in files.items():
        limit = LIMITS['lines'] if name.startswith('lines-') else LIMITS['kvb'] if name.startswith('kvb-') else LIMITS[name]
        if not path.is_file():
            warnings.append(f'{name}:missing')
        else:
            warning = size_warning(name, path.stat().st_size, limit)
            if warning:
                warnings.append(warning)
    nba_props = site / 'data/app/nba-props'
    if nba_props.is_dir():
        for path in sorted(nba_props.glob('*.json')):
            warning = size_warning(f'nba-matchup-props:{path.stem}', path.stat().st_size, LIMITS['nba-props'])
            if warning:
                warnings.append(warning)
    trends = site / 'data/app/trends'
    index = trends / 'index.json'
    if not index.is_file():
        warnings.append('trends-index:missing')
    if (site / 'data/app/trends.json').exists():
        warnings.append('trends-monolith:present')
    for path in trends.glob('*.json') if trends.is_dir() else ():
        if path.name != 'index.json':
            warning = size_warning(f'trend-shard:{path.name}', path.stat().st_size, LIMITS['trend-shard'])
            if warning:
                warnings.append(warning)
    return {'shellGzip': shell, 'lazyMoreGzip': lazy['lazy-more-gzip'], 'lazyPlayerGzip': lazy['lazy-player-gzip'],
            'lazyGamesGzip': lazy['lazy-games-gzip'], 'lazyFootballGameGzip': lazy['lazy-football-game-gzip'], 'lazyKvbGzip': lazy['lazy-kvb-gzip'],
            'issues': issues, 'warnings': warnings}


def main(site=SITE):
    result = check(site)
    print(json.dumps(result, sort_keys=True))
    for warning in result['warnings']:
        print(f'::warning title=Phone-first data budget::{warning}')
    return 1 if result['issues'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
