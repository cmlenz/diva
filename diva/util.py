# -*- coding: utf-8 -*-
#
# Copyright (C) 2007-2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

try:
    from hashlib import md5, sha1
except ImportError:
    from md5 import new as md5
    from sha import new as sha1
import os
import random

__all__ = ['distinct', 'hex_digest', 'import_string', 'parse_bool', 'truncate']
__docformat__ = 'restructuredtext en'


try:
    all = all
    any = any
except NameError:
    def any(S):
        for x in S:
            if x:
               return True
        return False

    def all(S):
        for x in S:
            if not x:
               return False
        return True


def builtin_resource(path):
    try:
        from pkg_resources import resource_filename
        return resource_filename(__name__, path)
    except ImportError:
        return os.path.join(os.path.dirname(__file__), path)


def decorate(wrapper, wrapped):
    for attr in ('__module__', '__name__', '__doc__'):
        setattr(wrapper, attr, getattr(wrapped, attr))
    for attr in ('__dict__',):
        getattr(wrapper, attr).update(getattr(wrapped, attr))
    wrapper._wrapped = wrapped
    return wrapper


def decorator(wrapped):
    return partial(decorate, wrapped=wrapped)


def get_decorated_function(func):
    while hasattr(func, '_wrapped'):
        func = func._wrapped
    return getattr(func, '_wrapped', func)


def distinct(iterable):
    """Yield all items in an iterable collection that are distinct.

    Unlike when using sets for a similar effect, the original ordering of the
    items in the collection is preserved by this function.

    >>> list(distinct([1, 2, 1, 3, 4, 4]))
    [1, 2, 3, 4]
    >>> list(distinct('foobar'))
    ['f', 'o', 'b', 'a', 'r']

    :param iterable: the iterable collection providing the data
    :return: the distinct items in the collection
    :rtype: ``iterator``
    """
    seen = set()
    for item in iter(iterable):
        if item not in seen:
            yield item
            seen.add(item)


def hex_digest(string, algo='sha1'):
    if algo == 'sha1':
        return sha1(str(string)).hexdigest()
    elif algo == 'md5':
        return md5(str(string)).hexdigest()
    raise ValueError('Unknown hash algorithm %r' % algo)


def import_string(string):
    """Import a module attribute as specified by the given string.
    
    The string should use dots to separate modules in the package hierarchy,
    and a colon to separate the module from the name of the attribute that
    should be returned:
    
    >>> import_string('os.path:join')   #doctest: +ELLIPSIS
    <function join at ...>
    
    That is basically the dynamic equivalent of ``from os.path import join``.
    
    If no colon separator is found, the string after the last dot is assumed to
    be the name of the attribute:
    
    >>> import_string('os.path.join')   #doctest: +ELLIPSIS
    <function join at ...>
    
    :param string: the string specifying what to import
    :return: the imported value
    """
    if ':' not in string:
        lastdot = string.rfind('.')
        assert lastdot > 0
        module, attrname = string[:lastdot], string[lastdot + 1:]
    else:
        module, attrname = string.split(':', 1)
    return getattr(__import__(module, {}, {}, [attrname]), attrname)


def parse_bool(value):
    """Convert a value that is likely a string to a boolean.
    
    If the value is a string, this function returns `True` if the text is any
    of "enabled", "on", "true", or "yes" (case is ignored):
    
    >>> parse_bool('Yes')
    True
    >>> parse_bool('disabled')
    False
    
    >>> parse_bool(True)
    True
    >>> parse_bool(0)
    False
    
    :param value: the value to convert to a boolean
    :return: the boolean result of the conversion
    :rtype: ``bool``
    """
    if isinstance(value, basestring):
        value = value.lower() in ('enabled', 'on', 'true', 'yes')
    return bool(value)


try:
    from functools import partial
except:
    class partial(object):

        def __init__(*args, **kw):
            self = args[0]
            self.fn, self.args, self.kw = (args[1], args[2:], kw)

        def __call__(self, *args, **kw):
            if kw and self.kw:
                d = self.kw.copy()
                d.update(kw)
            else:
                d = kw or self.kw
            return self.fn(*(self.args + args), **d)


try:
    from os.path import relpath
except ImportError:
    def relpath(path, start='.'):
        start_list = os.path.abspath(start).split(os.sep)
        path_list = os.path.abspath(path).split(os.sep)

        # Work out how much of the filepath is shared by start and path.
        i = len(os.path.commonprefix([start_list, path_list]))

        rel_list = [os.path.pardir] * (len(start_list) - i) + path_list[i:]
        return os.path.join(*rel_list)


def truncate(text, maxlen=75):
    """Truncate the given text to the specified number of maximum characters.

    >>> truncate('Lorem ipsum dolor sit amet.', 20)
    u'Lorem ipsum dolor \u2026'

    >>> truncate('Lorem ipsum dolor sit amet.', 40)
    u'Lorem ipsum dolor sit amet.'
    """
    if text is None:
        text = u''
    assert isinstance(text, basestring)
    if len(text) < maxlen:
        return unicode(text)
    truncated = text[:maxlen]
    cut_at = truncated.rfind(' ') + 1 or truncated.rfind('\n') + 1 or maxlen
    shortline = text[:cut_at].rstrip() + u' …'
    return shortline
