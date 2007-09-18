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

"""Error handling utilities."""

from collections import deque
from datetime import datetime, timedelta
import logging
import sys
from types import BuiltinFunctionType, FunctionType, GeneratorType, MethodType
from UserDict import DictMixin

from genshi.builder import tag
from genshi.core import Stream
from genshi.input import ParseError
from genshi.template import TemplateNotFound, TemplateSyntaxError
from paste.exceptions import collector, formatter
from paste.httpexceptions import HTTPException
from paste.request import construct_url

from webapp import app
from webapp.http import abort
from webapp.i18n import _
from webapp.mail import send_mail
from webapp.templating import output, render, serialize
from webapp.utils import get_source_lines, truncate

__all__ = ['debug', 'error']
__docformat__ = 'restructuredtext en'

log = logging.getLogger('webapp.errors')

_cache = {}
_cache_bytime = {}

@output('internals/debug.html')
def debug(request, response, exc_info=None, path=None, token=None):
    """Debugging controller function.
    
    Can take an exception and present a friendly, browsable traceback. If there
    is no exception, it displays the template context data, also in a browsable
    manner.
    
    The variable scope browsing is done via AJAX calls that are also handled by
    this function. For that to work, this controller must not be disabled in
    the routing configuration of the application.
    
    :param request: the HTTP request
    :param response: the HTTP response
    :param exc_info: the exception type, value, and traceback as tuple
                     (optional)
    :param path: the object node path (only for AJAX requests)
    :param token: the object graph cache token (only for AJAX requests)
    """
    global _cache, _cache_bytime
    request.environ['webapp.debugging'] = True

    # Purge outdated debug info from cache
    for time, key in [(time, key) for time, key in _cache_bytime.items()
                      if time < datetime.now() - timedelta(hours=1)]:
        del _cache[key]
        del _cache_bytime[time]

    if request.is_xhr:
        if path is not None and token is not None:
            key = token + ':' + path.split(':', 1)[0]
            data = _cache.get(key)
            if not data:
                abort(404)
            node = data.lookup(path)
            return render('internals/debug_node.html', node=node,
                          drillable=True)

        # This is a user XHR, so the best thing we can do here is render a
        # plain-text traceback
        assert exc_info
        exc_data = collector.collect_exception(*exc_info)
        response.status_code = 500
        return formatter.format_text(exc_data)

    token = str(id(request))
    tmpl_data = {
        'context': None,
        'drillable': _is_drillable(request.environ),
        'exception': False,
        'token': token
    }

    if hasattr(app.ctxt, 'context'):
        context = app.ctxt.context
        ctxt = ObjectTree(context, 'context')
        for node in ctxt:
            if node.name in context.frames[0]:
                node.highlight = True
        cache_key = token + ':context'
        _cache[cache_key] = ctxt
        _cache_bytime[datetime.now()] = cache_key
        tmpl_data['context'] = ctxt

    if exc_info:
        response.status_code = 500
        exc = exc_info[1]
        exc_data = collector.collect_exception(*exc_info)

        tmpl_data['exception'] = True
        tmpl_data['exc_type'] = exc_data.exception_type.__name__
        tmpl_data['get_source_lines'] = get_source_lines

        frames = []
        if isinstance(exc, (ParseError, TemplateSyntaxError)):
            tmpl_data['exc_value'] = exc.msg
            tmpl_data['template'] = {
                'filename': exc.filename,
                'lineno': exc.lineno
            }

        else:
            tmpl_data['exc_value'] = exc_data.exception_value
            tmpl_data['template'] = None

            tb = exc_info[2]
            for frame in exc_data.frames:
                frame_locals = ObjectTree(tb.tb_frame.f_locals, str(frame.tbid))
                cache_key = token + ':' + str(frame.tbid)
                _cache[cache_key] = frame_locals
                _cache_bytime[datetime.now()] = cache_key
                if frame.traceback_hide == 'before_and_this':
                    del frames[:]
                elif not frame.traceback_hide:
                    frames.append((frame, frame_locals))
                tb = tb.tb_next

        tmpl_data['frames'] = frames

    return render(**tmpl_data)

@output('error.html')
def error(request, response, exc_info):
    """Controller for displaying friendly error pages.
    
    :param request: the HTTP request
    :param response: the HTTP response
    :param exc_info: the exception type, value, and traceback as a tuple
    """
    try:
        return render('error/%s.html' % response.status_code, error=exc_info[1])
    except TemplateNotFound, e:
        return render(error=exc_info[1])

def error_filter(request, response, chain):
    debug_enabled = app.config.get('debug', '').lower() == 'true'
    try:
        try:
            retval = chain.next()(request, response, chain)
            if debug_enabled and 'debug' in request.GET:
                return serialize(Stream(list(debug(request, response))))
            return retval

        except Exception, e:
            if isinstance(e, HTTPException) or \
                    'webapp.testing' in request.environ:
                raise
            exc_info = sys.exc_info()
            log.exception(e)
            try:
                if debug_enabled and 'webapp.debugging' not in request.environ:
                    try:
                        output = debug(request, response, exc_info)
                        if not isinstance(output, Stream):
                            return output
                        return serialize(Stream(list(output)))
                    except:
                        log.error('Error occurred when trying to generate '
                                  'debug page', exc_info=True)
            finally:
                _send_error_mail(exc_info, request.environ)
            abort(500)

    except HTTPException, e:
        response.status_code = e.code
        response.headers = response.headers.fromlist(e.headers)
        return serialize(error(request, response, sys.exc_info()))

def _is_drillable(environ):
    if environ['wsgi.multiprocess'] or environ['wsgi.run_once']:
        return False
    return True

def _send_error_mail(exc_info, environ):
    from_address = app.config.get('error_email_from')
    to_addresses = [a.strip() for a in app.config.get('email_to', '').split(',')]
    if not from_address or not to_addresses:
        log.warn('"error_email_from" or "email_to" not configured, not sending '
                 'error mail')
        return

    lines = []
    lines += [_('URL: %(url)s', url=construct_url(environ)), '', '']
    lines += [_('Traceback:'), '']
    exc_data = collector.collect_exception(*exc_info)
    traceback = formatter.format_text(exc_data)
    lines += traceback.splitlines()
    lines += ['', '']
    lines += [_('Environment:'), '']
    for key in sorted(environ.keys()):
        lines += ['%s = %r' % (key, environ[key])]
    text = '\n'.join(lines)
    try:
        send_mail(_('[ERROR] %(type)s: %(value)s', type=exc_info[0].__name__,
                    value=exc_info[1]), text, from_address, to_addresses)
    except Exception, e:
        log.exception(e)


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
                value = self.value
                if not isinstance(self.value, unicode):
                    value = unicode(self.value, 'utf-8', 'replace')
                return tag.q(truncate(value, 60)).generate()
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
