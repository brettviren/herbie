import time
import sexpdata
from anytree import Node
from importlib import import_module


def available(thing="task"):
    '''
    Return list of things available from a thing.
    '''
    mod = import_module(f'herbie.{thing}s')
    lines = list()
    for one in dir(mod):
        if one.startswith(thing + "_"):
            lines.append(one.split('_',1)[1])
    return lines


def stringify(something, ending=None):
    if not isinstance(something, str):
        # fixme: assume sequence, but better test for this type directly
        something = '\n'.join(something)
    if ending is not None:
        something += ending
    return something

def tree_from_sexp(sexp, parent=None):
    '''
    Transform a sexp from "hc dump" and to a more regularized node tree.
    '''
    index = 0
    if parent:
        index = len(parent.children)
    node = binode(parent, index)
    top = sexp.pop(0)
    ## api change?
    #node.what = top.value()
    node.what = top
    setattr(node, node.what, True)

    node.attrs = list()

    for term in sexp:
        if isinstance(term, list):
            tree_from_sexp(term, node)
            continue

        val = term
        try:
            key,value = val.split(":",1)
        except ValueError:
            key = val
            value = None

        if key not in ["window"]:
            node.attrs.append(val)

        if key in ["vertical", "horizontal"]:
            node.orient = key
            parts = value.split(":")
            node.ratio = float(parts.pop(0))
            if parts:
                node.selection=int(parts.pop(0))
            continue

        if key == "grid":
            node.orient = key
            node.grid = int(value)
            continue

        if key == "max":
            continue

        if key.startswith("0x"):
            wids = getattr(node, "wids", list())
            wids.append(val)
            node.wids = wids
            continue

        if key == "window":
            windows = getattr(node, "windows", list())
            windows.append(value)
            node.windows = windows
            continue

        raise ValueError(f'Unknown: {term}')
    if node.what == "clients" and not node.attrs:
        node.attrs.append("vertical:0")
    return node

def make_tree(dump):
    '''
    Parse output of "hc dump" into a tree
    '''
    sexp = sexpdata.loads(dump)
    return tree_from_sexp(sexp)

def binode(parent=None, name="",**kwds):
    '''
    Produce a node assuring a binary tree is kept
    '''
    if parent is None:
        return Node(name or "top", **kwds)
    n = len(parent.children)
    if n > 1:
        raise ValueError("binary tree")
    if not name:
        name=n
    return Node(name, parent=parent, **kwds)



def render_split(node):
    '''
    Render tree back to the sexp suitable for 'hc load'
    '''
    csplits = list()
    for child in node.children:
        csplit = render_split(child)
        if csplit:
            csplits.append(csplit)
    children = ''
    if csplits:
        children = ' '
        children += ' '.join(csplits)
    attrs = ' '.join(node.attrs)
    return f'({node.what} {attrs}{children})'



