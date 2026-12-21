"""One leg per line; never compress a ticket into a paragraph to fit X."""
import re


def layout(heading, legs, footer=''):
    rows = [str(leg).strip() for leg in legs]
    if not rows or any(not row or '\n' in row or '\r' in row for row in rows):
        raise ValueError('Each parlay leg needs one nonempty line')
    return '\n\n'.join(part for part in (heading.strip(), '\n'.join(rows), footer.strip()) if part)


def owner_ticket(item):
    """Build from stored legs, not an operator's comma-separated summary."""
    legs = item.get('legs') or []
    rows = [leg.get('title', '') if isinstance(leg, dict) else leg for leg in legs]
    # Abbreviate only explicit market words; retain names, thresholds and periods.
    replacements = {'first-quarter': '1Q', 'rushing yards': 'rush yds',
                    'receiving yards': 'rec yds', 'passing yards': 'pass yds',
                    'receptions': 'catches', 'alternate spread': 'alt spread',
                    'moneyline': 'ML'}
    for old, new in replacements.items():
        rows = [re.sub(r'\b' + re.escape(old) + r'\b', new, row, flags=re.I) for row in rows]
    # Every leg shows its own price (owner, Dec 21); all of them or none, so a line never looks forgotten.
    prices = [leg.get('odds') if isinstance(leg, dict) else None for leg in legs]
    if prices and all(type(price) is int and abs(price) >= 100 for price in prices):
        rows = [f'{row} {price:+d}' for row, price in zip(rows, prices)]
    heading = f"My {len(rows)}-leg parlay · {int(item['odds']):+d} {item['book']}"
    if item.get('priceBoosted'):
        heading += f" boosted ({int(item['baseOdds']):+d} before boost)"
    return layout(heading, rows)


def one_per_line(text):
    """A ticket caption written with its legs in a row ("A ML • B ML • C ML") gets one leg per line."""
    return '\n'.join('\n'.join(part.strip() for part in line.split(' • ')) if line.count(' • ') >= 1 else line
                     for line in text.split('\n'))


def last_names(legs, rows):
    """Each leg's line without the player's first name, unless two players on the ticket would then read the same."""
    short = [str(leg.get('player') or '').partition(' ')[2] for leg in legs]
    return [row.replace(leg['player'], name, 1) if name and short.count(name) == 1 else row
            for leg, name, row in zip(legs, short, rows)]


def compact_prop(leg):
    """Keep the full player name and the original half-line on longer tickets."""
    if not leg.get('player'):
        return re.sub(r'\bmoneyline\b', 'ML', str(leg['title']), flags=re.I)      # a side or a moneyline
    markets = {'car': 'carries', 'rec': 'rec', 'rushYds': 'rush yds', 'recYds': 'rec yds',
               'passYds': 'pass yds', 'att': 'pass att', 'cmp': 'comp',
               'pts': 'pts', 'reb': 'reb', 'ast': 'ast'}
    side = {'over': 'O', 'under': 'U'}[leg['direction']]
    return f"{leg['player']} {side}{leg['line']:g} {markets[leg['market']]}"
