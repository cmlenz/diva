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

"""Mapping of incoming requests to controllers."""

import logging
from pkg_resources import resource_filename
import re
import sys
from types import FunctionType
from urllib import urlencode, quote

from paste.request import resolve_relative_url

from webapp import app
from webapp.http import abort
from webapp.utils import relpath

__all__ = ['Routing', 'path_to', 'abs_url', 'redirect_to']
__docformat__ = 'restructuredtext en'

log = logging.getLogger('webapp.routing')


class Routing(object):
    """URL routing and generation.
    
    >>> def start():
    ...     print 'Start'
    >>> def detail(id):
    ...     print 'Details for %d' % id
    >>> def edit(id):
    ...     print 'Editor for %d' % id
    
    >>> map = Routing()
    >>> map.add('/', start, name='start')
    >>> map.add('/movies/{id:\d+}', detail, name='view_movie')
    >>> map.add('/movies/{id:\d+}/edit', edit, name='edit_movie')
    >>> map.add('/media/{path:.+}', name='media')
    
    >>> func, params = map.match('/')
    >>> func(**params)
    Start
    >>> func, params = map.match('/movies/1')
    >>> func(**params)
    Details for 1
    >>> func, params = map.match('/movies/1/edit')
    >>> func(**params)
    Editor for 1
    >>> map.match('/media/style/layout.css')
    (None, None)

    >>> print map.generate(start)
    /
    >>> print map.generate(detail, id=1)
    /movies/1
    
    >>> print map.generate('start')
    /
    >>> print map.generate('view_movie', id=1)
    /movies/1
    >>> print map.generate('view_movie', id=1, format='rss')
    /movies/1?format=rss
    >>> print map.generate('media', 'style/layout.css')
    /media/style/layout.css
    """
    # TODO: Locking

    def __init__(self, filename=None):
        self.filename = filename
        self.routes = []
        self.lookup = {}
        self.mounts = []

    def __repr__(self):
        return '<%s %r>' % (self.__class__.__name__, self.filename)

    def add(self, path, target=None, name=None, defaults=None):
        info = dict(path=path, target=target, name=name, names=[], vars={},
                    defaults=defaults or {})
        template = []
        pattern = ['^']
        for idx, part in enumerate([p.split('}') for p in path.split('{')]):
            if len(part) > 1:
                spec = part.pop(0).split(':', 1)
                if len(spec) == 1:
                    varname, req = spec[0], '[^/]+'
                else:
                    varname, req = spec
                info['names'].append(varname)
                if req in ('\d', '\d+'):
                    info['vars'][varname] = int
                else:
                    info['vars'][varname] = unicode
                pattern.append('(?P<%s>%s)' % (varname, req))
                template.append('%%(%s)s' % varname)
            if part[0]:
                pattern.append(re.escape(part[0]))
                template.append(part[0].replace('%', '%%'))
        pattern.append('$')
        pattern = u''.join(pattern)
        template = u''.join(template)

        idx = len(self.routes)
        self.routes.append((re.compile(pattern), template, info))
        if target is not None:
            if not isinstance(target, basestring):
                if not isinstance(target, FunctionType):
                    raise TypeError('target must be either a string or a '
                                    'function')
                target = ':'.join([target.__module__, target.__name__])
            self.lookup.setdefault(target, idx)
        if name is not None:
            self.lookup.setdefault(name, idx)

    def generate(self, target, *args, **kwargs):
        if not isinstance(target, basestring):
            if not isinstance(target, FunctionType):
                raise TypeError('target must be either a string or a function')
            target = ':'.join([target.__module__, target.__name__])

        arglist = list(args)
        idx = self.lookup.get(target)
        if idx is None:
            # Delegate to mounted routes
            for prefix, routing in self.mounts:
                result = routing.generate(target, *args, **kwargs)
                if result is not None:
                    return prefix + result
            return None
        regex, template, info = self.routes[idx]

        arglist = list(args)
        argdict = {}
        for name in info['names']:
            if arglist:
                value = arglist.pop(0)
            else:
                value = kwargs.pop(name, None)
            if value is None:
                value = ''
            argdict[name] = quote(unicode(value).encode('utf-8'))
        result = template % argdict
        # FIXME: better error handling/reporting

        if kwargs:
            for name, value in kwargs.items():
                if value is None:
                    del kwargs[name]
            if kwargs:
                return result + '?' + urlencode(kwargs)

        return result

    def match(self, path, **kwargs):
        for regex, template, info in self.routes:
            match = regex.match(path)
            if match:
                target = info['target']
                if target is None:
                    return None, None

                log.debug('Route %r matched request to %r',
                          ': '.join(filter(None, [info['name'], info['path']])),
                          path)
                params = info['defaults'].copy()
                params.update(kwargs)
                for name, value in match.groupdict().items():
                    params[str(name)] = info['vars'][name](value)

                log.debug('Dispatch to %s with parameters %r', target, params)
                return self._resolve(target), params

        # Delegate to mounted routes
        for prefix, routing in self.mounts:
            if path.startswith(prefix):
                log.debug('Looking up %r in mount from %r with prefix %r', path,
                          relpath(routing.filename), prefix)
                target, params = routing.match(path[len(prefix):])
                if target is not None:
                    return target, params

        return None, None

    @classmethod
    def load(cls, file):
        if isinstance(file, basestring):
            fileobj = open(file, 'U')
            try:
                routing = cls(filename=file)._parse(fileobj)
            finally:
                fileobj.close()
        else:
            routing = cls(filename=getattr(file, 'name', None))._parse(file)
        if routing.filename:
            try:
                from paste.reloader import watch_file
                watch_file(routing.filename)
            except ImportError:
                pass
        return routing

    def mount(self, routing, prefix=''):
        if isinstance(routing, basestring):
            routing = Routing.load(routing)
        self.mounts.append((prefix, routing))
        return self

    _ROUTE_RE = re.compile(r'(?:(?P<name>\w+):\s+)?(?P<path>/\S*)?'
                           r'(?:\s*->\s*(?P<target>[\w.:]+)$)?')
    _DEFAULT_RE = re.compile(r'\s+(?P<name>\w+)?\s+=\s*(?P<value>.*)\s*$')
    def _parse(self, fileobj, match_route=_ROUTE_RE.match,
               match_default=_DEFAULT_RE.match):
        route = None
        for line in fileobj:
            line = line.rstrip('\n')
            if line and not line.lstrip().startswith('#'):
                if route:
                    match = match_default(line)
                    if match:
                        name, value = match.group(1, 2)
                        route[3][name] = eval(value)
                        continue
                    else:
                        self.add(*route)
                match = match_route(line)
                if not match:
                    raise ValueError('Malformed routing: %r' % line)
                name, path, target = match.group(1, 2, 3)
                route = (path or '', target, name, {})
        if route:
            self.add(*route)
        return self

    def _resolve(self, target):
        if isinstance(target, basestring):
            try:
                modname, attrname = target.split(':')
                __import__(modname, globals(), globals(), [attrname])
                return getattr(sys.modules[modname], attrname)
            except (AttributeError, ImportError), e:
                log.error('Could not resolve %r: %s', target, e, exc_info=True)
                return None
        return target


class PathBuilder(object):

    def __init__(self, base=None):
        self.base = base

    def __call__(self, *args, **kwargs):
        args = list(args)
        if self.base is None:
            target = args.pop(0)
        else:
            target = self.base
        retval = app.routing.generate(target, *args, **kwargs)
        if retval is None:
            raise ValueError('No route for target %r' % target)
        return retval

    def __getattr__(self, name):
        return PathBuilder(name)

    def __repr__(self):
        if self.base is None:
            return '<%s>' % self.__class__.__name__
        else:
            return '<%s %r>' % (self.__class__.__name__, self.base)


path_to = PathBuilder()

def abs_url(path):
    return resolve_relative_url(path, app.ctxt.environ)

def redirect_to(target, *args, **kwargs):
    if isinstance(target, basestring):
        if not (target.startswith('http://') or target.startswith('https://')):
            if not target.startswith('/'):
                target = path_to(target, *args, **kwargs)
            target = abs_url(target)
    else:
        target = abs_url(path_to(target, *args, **kwargs))

    if kwargs:
        for name, value in kwargs.items():
            if value is None:
                del kwargs[name]
        if kwargs:
            target += ['?', '&'][int('?' in target)] + urlencode(kwargs)
    log.debug('Redirect to %s', target)
    abort(301, headers=[('Location', target)])
