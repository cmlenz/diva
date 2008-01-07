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

import calendar
from datetime import datetime
from email.Utils import formatdate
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

    # FIXME: intelligently handle encodings, somehow
    if os.path.isfile(filename):
        fileobj = open(filename, 'U')
        try:
            lines = fileobj.readlines()
            if not lines:
                return (), None, ()
            lbound = max(0, lineno - 1 - context)
            ubound = lineno + context

            before = [l.decode('utf-8').rstrip('\n') for l in lines[lbound:lineno - 1]]
            line = lines[lineno - 1].decode('utf-8').rstrip('\n')
            after = [l.decode('utf-8').rstrip('\n') for l in lines[lineno:ubound]]

            return before, line, after
        finally:
            fileobj.close()
    return (), None, ()

def http_date(date=None):
    if not date:
        date = datetime.now()
    timestamp = calendar.timegm(date.timetuple())
    return formatdate(timestamp, usegmt=True)

def match_ip(cidr, ip=None):
    if ip is None:
        from webapp.http import request
        ips = request.headers.get('X-Forwarded-For')
        if ips:
            ip = ips.split(',')[-1].strip()
        else:
            ip = request.environ.get('REMOTE_HOST',
                                     request.environ['REMOTE_ADDR'])
    if not '/' in cidr:
        return cidr == ip
    else:
        try:
            b,m = cidr.split('/')
            shift = 32 - int(m)
            a1 = struct.unpack('!L', socket.inet_aton(b))[0] >> shift
            a2 = struct.unpack('!L', socket.inet_aton(ip))[0] >> shift
            return a1 == a2
        except:
            return False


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
