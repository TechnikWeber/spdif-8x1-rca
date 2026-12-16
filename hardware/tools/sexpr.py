"""Minimal S-expression reader/writer for KiCad files.

Atoms are returned as Python str; quoted strings are returned as QStr so that
they can be written back with quotes.
"""


class QStr(str):
    """A string that was (or must be) quoted in the S-expression."""


def parse(text):
    pos = 0
    n = len(text)
    stack = [[]]
    while pos < n:
        c = text[pos]
        if c in ' \t\r\n':
            pos += 1
        elif c == '(':
            stack.append([])
            pos += 1
        elif c == ')':
            lst = stack.pop()
            stack[-1].append(lst)
            pos += 1
        elif c == '"':
            pos += 1
            buf = []
            while True:
                c2 = text[pos]
                if c2 == '\\':
                    nxt = text[pos + 1]
                    buf.append({'n': '\n', 't': '\t', '"': '"', '\\': '\\'}.get(nxt, nxt))
                    pos += 2
                elif c2 == '"':
                    pos += 1
                    break
                else:
                    buf.append(c2)
                    pos += 1
            stack[-1].append(QStr(''.join(buf)))
        else:
            start = pos
            while pos < n and text[pos] not in ' \t\r\n()':
                pos += 1
            stack[-1].append(text[start:pos])
    return stack[0]


def _q(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'


def dump(node, indent=0, inline_depth=0):
    """Serialise a node; short lists are written on one line."""
    if isinstance(node, QStr):
        return _q(node)
    if isinstance(node, str):
        return node
    if isinstance(node, (int,)):
        return str(node)
    if isinstance(node, float):
        return fmt(node)
    # list
    parts = [dump(x, indent + 1) for x in node]
    one = '(' + ' '.join(parts) + ')'
    if len(one) <= 100 and '\n' not in one:
        return one
    pad = '\t' * (indent + 1)
    out = '(' + parts[0]
    for p in parts[1:]:
        out += '\n' + pad + p
    out += '\n' + '\t' * indent + ')'
    return out


def fmt(v):
    s = ('%.4f' % v).rstrip('0').rstrip('.')
    if s in ('-0', ''):
        s = '0'
    return s


def find(node, key):
    """First child list whose head is key."""
    for x in node:
        if isinstance(x, list) and x and x[0] == key:
            return x
    return None


def find_all(node, key):
    return [x for x in node if isinstance(x, list) and x and x[0] == key]
