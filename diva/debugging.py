# -*- coding: utf-8 -*-
#
# Copyright (C) 2007-2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

"""Basic over the web debugging."""

from collections import deque
from datetime import datetime, timedelta
import linecache
import logging
import os
import traceback
from types import BuiltinFunctionType, FunctionType, GeneratorType, MethodType
from UserDict import DictMixin

from diva import app
from diva.http import abort
from diva.templating import output, render
from diva.util import truncate
from genshi.builder import tag
from genshi.input import ParseError
from genshi.template import TemplateSyntaxError

__all__ = ['debug']
__docformat__ = 'restructuredtext en'

log = logging.getLogger('diva.debugging')

_cache = {}
_cache_bytime = {}


@output('_internals/debug.html')
def debug(request, response, exc_info=None, path=None, safe=False):
    """Debugging request handler.
    
    Can take an exception and present a friendly, browsable traceback. If there
    is no exception, it displays the template context data, also in a browsable
    manner.
    
    The variable scope browsing is done via AJAX calls that are also handled by
    this function. For that to work, this handler must not be disabled in
    the routing configuration of the application.
    
    :param request: the HTTP request
    :param response: the HTTP response
    :param exc_info: the exception type, value, and traceback as tuple
                     (optional)
    :param path: the object node path (only for AJAX requests)
    :param safe: whether the debug page should exclude the layout template
    """
    global _cache, _cache_bytime
    request.environ['diva.debugging'] = True

    # Purge outdated debug info from cache
    for time, key in [(time, key) for time, key in _cache_bytime.items()
                      if time < datetime.now() - timedelta(hours=1)]:
        del _cache[key]
        del _cache_bytime[time]

    if request.is_xhr:
        token = request.GET.get('token')
        if path is not None and token is not None:
            key = token + ':' + path.split(':', 1)[0]
            data = _cache.get(key)
            if not data:
                abort(404)
            node = data.lookup(path)
            return render('_internals/debug_node.html', node=node, safe=safe,
                          drillable=True)

        # This is a user XHR, so the best thing we can do here is render a
        # plain-text traceback
        assert exc_info
        response.status_int = 500
        response.content_type = 'text/plain'
        response.charset = 'utf-8'
        return traceback.format_tb(exc_info[2])

    token = str(id(request))
    tmpl_data = {
        'context': None,
        'drillable': _is_drillable(request.environ),
        'exception': False,
        'safe': safe,
        'token': token
    }

    if hasattr(app.ctxt, 'context'):
        context = app.ctxt.context
        ctxt = ObjectTree(context, 'context')
        cache_key = token + ':context'
        _cache[cache_key] = ctxt
        _cache_bytime[datetime.now()] = cache_key
        tmpl_data['context'] = ctxt

    if exc_info:
        response.status_int = 500
        exc = exc_info[1]

        tmpl_data['exception'] = True
        tmpl_data['exc_type'] = type(exc).__name__
        tmpl_data['exc_value'] = exc_info[1]
        tmpl_data['get_source_lines'] = _get_source_lines

        frames = []
        for frame in _filter_traceback(_extract_traceback(exc_info[2])):
            tbid = str(id(frame))
            flocals = ObjectTree(frame['locals'], tbid)
            cache_key = token + ':' + tbid
            _cache[cache_key] = flocals
            _cache_bytime[datetime.now()] = cache_key
            frames.append((frame, flocals))

        tmpl_data['frames'] = frames

    return render(**tmpl_data)


def _extract_traceback(tb):
    frames = []
    while tb:
        tb_frame = tb.tb_frame
        f_locals = tb_frame.f_locals
        f_code = tb_frame.f_code
        frames.append({
            'filename': f_code.co_filename,
            'lineno': tb.tb_lineno,
            'locals': f_locals,
            'name': f_code.co_name,
            'args': [
                f_code.co_varnames[i] for i in range(f_code.co_argcount)
            ],
            'hide': tb_frame.f_locals.get('__traceback_hide__')
        })
        tb = tb.tb_next
    return frames


def _filter_traceback(frames):
    hidden = False
    retval = []
    for idx, frame in enumerate(frames):
        hide = frame['hide']
        if hide in ('before', 'before_and_this'):
            del retval[:]
            hidden = False
            if hide == 'before_and_this':
                continue
        elif hide in ('reset', 'reset_and_this'):
            hidden = False
            if hide == 'reset_and_this':
                continue
        elif hide in ('after', 'after_and_this'):
            hidden = True
            if hide == 'after_and_this':
                continue
        elif hidden:
            continue
        if not hide:
            retval.append(frame)
    return retval


def _get_source_lines(filename, lineno, context=3):
    if not filename or not lineno or not os.path.isfile(filename):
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


def _is_drillable(environ):
    if environ['wsgi.multiprocess'] or environ['wsgi.run_once']:
        return False
    return True


class ObjectTree(object):
    """Represents the root of a hierarchical object namespace."""

    def __init__(self, d, prefix):
        self.tree = {}
        self.idmap = {}
        self.toplevel = []
        for name, value in sorted(d.items()):
            path = '%s:%s' % (prefix, name)
            node = ObjectNode(self, name, value, path)
            self.tree[path] = node
            self.idmap[id(value)] = node
            self.toplevel.append(node)

    def __iter__(self):
        return iter(self.toplevel)

    def _add(self, name, value, path):
        child = ObjectNode(self, name, value, path)
        self.tree[path] = child
        self.idmap[id(value)] = child
        return child

    def expand(self, node):
        if node.is_collection:
            if isinstance(node.value, (dict, DictMixin)):
                for name, value in sorted(node.value.items()):
                    yield self._add("['%s']" % name, value,
                                    '%s.%s' % (node.path, name))
            elif isinstance(node.value, (list, tuple, deque)):
                for idx, value in enumerate(node.value):
                    yield self._add('[%d]' % idx, value,
                                    '%s.%d' % (node.path, idx))
            elif isinstance(node.value, (set, frozenset)):
                for idx, value in enumerate(node.value):
                    yield self._add("", value, '%s.%d' % (node.path, idx))
        else:
            for name in dir(node.value):
                if name.startswith('_'):
                    continue
                try:
                    value = getattr(node.value, name)
                except Exception, e:
                    value = str(e)
                if type(value) in (FunctionType, GeneratorType, MethodType):
                    continue
                yield self._add(name, value, '%s.%s' % (node.path, name))

    def lookup(self, path):
        return self.tree[path]


class ObjectNode(object):
    """Represents a single named node in the object graph."""

    COLLECTION_TYPES = (dict, DictMixin, list, tuple, set, frozenset, deque)
    SCALAR_TYPES = (bool, int, long, float, basestring)
    FUNCTION_TYPES = (BuiltinFunctionType, FunctionType, GeneratorType,
                      MethodType)

    def __init__(self, root, name, value, path):
        self.root = root
        self.name = name
        if type(value) is str:
            value = repr(value)[1:-1]
        self.value = value
        self.path = path
        self.highlight = False

    def __iter__(self):
        return self.root.expand(self)

    def __repr__(self):
        return '<%s %r %r %r>' % (self.__class__.__name__, self.name,
                                  self.value, self.path)

    @property
    def full_name(self):
        return self.path[self.path.index('.') + 1:] + ' ' + self.short_type

    def is_expandable(self):
        try:
            if self.value is None or self.is_function:
                return False
            if isinstance(self.value, (bool, int, long, float)):
                return False
            if isinstance(self.value, basestring):
                return len(self.value) > 60
            if self.is_collection:
                return len(self.value) > 0
            return True
        except:
            return False
    is_expandable = property(is_expandable)

    @property
    def is_collection(self):
        return isinstance(self.value, self.COLLECTION_TYPES)

    @property
    def is_function(self):
        return type(self.value) in self.FUNCTION_TYPES

    @property
    def is_scalar(self):
        if self.value is None:
            return True
        return isinstance(self.value, self.SCALAR_TYPES)

    @property
    def is_string(self):
        return isinstance(self.value, basestring)

    @property
    def short_value(self):
        if self.is_scalar:
            if isinstance(self.value, basestring):
                return tag.q(truncate(self.value, 60)).generate()
            else:
                return truncate(repr(self.value), 60)
        elif self.is_collection:
            if isinstance(self.value, (dict, DictMixin)):
                return u'{…}'
            elif isinstance(self.value, list):
                return u'[…]'
            elif isinstance(self.value, tuple):
                return u'(…)'
            elif isinstance(self.value, set):
                return u'set([…])'
            elif isinstance(self.value, frozenset):
                return u'frozenset([…])'
            elif isinstance(self.value, deque):
                return u'deque([…])'
        else:
            try:
                return tag.code(truncate(str(self.value), 60))
            except:
                return '?'

    @property
    def short_type(self):
        if type(self.value).__name__ == 'instance':
            return '<%s>' % self.value.__class__.__name__
        elif self.value is not None:
            return '<%s>' % type(self.value).__name__
        return ''

    @property
    def long_type(self):
        return str(type(self.value))
