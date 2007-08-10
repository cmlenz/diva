# -*- coding: utf-8 -*-
#
# Copyright (C) 2007 Edgewall Software
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution. The terms
# are also available at http://webapp.edgewall.org/wiki/License.
#
# This software consists of voluntary contributions made by many
# individuals. For the exact contribution history, see the revision
# history and logs, available at http://webapp.edgewall.org/log/.

"""Various helper functions intended for use in templates to help address
common tasks in presentation logic.
"""

from webapp.utils import truncate

__all__ = ['classes', 'group', 'separated', 'truncate']
__docformat__ = 'restructuredtext en'

def classes(*args, **kwargs):
    """Helper function for dynamically assembling a list of CSS class names
    in templates.
    
    Any positional arguments are added to the list of class names. All
    positional arguments must be strings:
    
    >>> classes('foo', 'bar')
    u'foo bar'
    
    In addition, the names of any supplied keyword arguments are added if they
    have a truth value:
    
    >>> classes('foo', bar=True)
    u'foo bar'
    >>> classes('foo', bar=False)
    u'foo'
    
    If none of the arguments are added to the list, this function returns
    `None`:
    
    >>> classes(bar=False)
    """
    classes = list(filter(None, args)) + [k for k, v in kwargs.items() if v]
    if not classes:
        return None
    return u' '.join(classes)

def group(iterable, num, predicate=None):
    """Combines the elements produced by the given iterable so that every `num`
    items are returned as a tuple.
    
    >>> items = [1, 2, 3, 4]
    >>> for item in group(items, 2):
    ...     print item
    (1, 2)
    (3, 4)
    
    The last tuple is padded with ``None`` values if its' length is smaller than
    `num`.
    
    >>> items = [1, 2, 3, 4, 5]
    >>> for item in group(items, 2):
    ...     print item
    (1, 2)
    (3, 4)
    (5, None)
    
    The optional `predicate` parameter can be used to flag elements that should
    not be packed together with other items. Only those elements where the
    predicate function returns True are grouped with other elements, otherwise
    they are returned as a tuple of length 1:
    
    >>> items = [1, 2, 3, 4]
    >>> for item in group(items, 2, lambda x: x != 3):
    ...     print item
    (1, 2)
    (3,)
    (4, None)

    :param iterable: the iterable to group
    :param num: the number of items to pack into each tuple
    :param predicate: an optional function called with the current item on every
                      iteration; if the function returns ``False`` that item is
                      emitted as a singleton tuple
    """
    buf = []
    for item in iterable:
        flush = predicate and not predicate(item)
        if buf and flush:
            buf += [None] * (num - len(buf))
            yield tuple(buf)
            del buf[:]
        buf.append(item)
        if flush or len(buf) == num:
            yield tuple(buf)
            del buf[:]
    if buf:
        buf += [None] * (num - len(buf))
        yield tuple(buf)

def separated(items, separator=', '):
    """Separates a sequence of items by the specified string.
    
    >>> list(separated(['Peter', 'Paul', 'Mary']))
    [('Peter', ', '), ('Paul', ', '), ('Mary', None)]

    >>> list(separated([]))
    []
    
    :param items: the iterable to separate
    :param separator: the string (or other object) to use to separate the items
    """
    items = iter(items)
    last = items.next()
    for i in items:
        yield last, separator
        last = i
    yield last, None
