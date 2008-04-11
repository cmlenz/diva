# -*- coding: utf-8 -*-
#
# Copyright (C) 2007-2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

import calendar
from datetime import datetime
import linecache
import os
import socket
import struct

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

def get_source_lines(filename, lineno, context=3):
    if not filename or not lineno:
        return (), None, ()

    if not os.path.isfile(filename):
        return (), None, ()

    before, line, after = [], None, []
    for curno in range(lineno - context, lineno + context + 1):
        string = linecache.getline(filename, curno)
        if not len(string):
            continue
        string = string.rstrip('\n')
        if isinstance(string, str):
            try:
                string = string.decode('utf-8')
            except UnicodeDecodeError:
                string = string.decode('iso-8859-1')
        if curno < lineno:
            before.append(string)
        elif curno > lineno:
            after.append(string)
        else:
            line = string
    return before, line, after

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
