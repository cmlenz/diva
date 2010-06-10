# -*- coding: utf-8 -*-
#
# Copyright (C) 2007-2009 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

"""Mapping of incoming requests to request handler functions."""

import logging
import os
import re
import sys
from types import FunctionType
from urllib import urlencode, quote
from urlparse import urlsplit, urlunsplit

from diva import app
from diva.server import watch_file
from diva.util import import_string, relpath
from webob.exc import HTTPMovedPermanently

__all__ = ['Routing', 'path_to', 'abs_url', 'redirect_to']
__docformat__ = 'restructuredtext en'

log = logging.getLogger('diva.routing')


class Routing(object):
    r"""URL routing and generation.
    
    >>> def start():
    ...     print 'Start'
    >>> def detail(id):
    ...     print 'Details for %d' % id
    >>> def edit(id):
    ...     print 'Editor for %d' % id
    
    >>> map = Routing().add('/', start, name='start') \
    ...                .add('/movies/{id:\d+}', detail, name='view_movie') \
    ...                .add('/movies/{id:\d+}/edit', edit, name='edit_movie') \
    ...                .add('/media/{path:.+}', name='media')
    
    Note how the ``add()`` method returns the `Routing` object itself to allow
    chaining the addition of multiple routes.
    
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

    def __init__(self, filename=None):
        self.filename = filename
        self.routes = []
        self.lookup = {}
        self.reroutes = {}
        self.mounts = []

    def __repr__(self):
        return '<%s %r>' % (self.__class__.__name__, self.filename)

    def add(self, path, target=None, name=None, defaults=None):
        """Add a path to the routing.
        
        :param path: the path pattern to match
        :param target: the target function, either a string of the form
                       ``package.module:func``, or a function object
        :param name: the name of the route
        :param defaults: a dictionary of default parameters to provide when
                         calling the function
        """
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

        return self

    def generate(self, target, *args, **kwargs):
        """Generate a URL for the given route.
        
        :param target: the name or target function of the route
        :param args: any positional arguments
        :param kwargs: any keyword arguments
        """
        if not isinstance(target, basestring):
            if not isinstance(target, FunctionType):
                raise TypeError('target must be either a string or a function')
            target = ':'.join([target.__module__, target.__name__])

        arglist = list(args)
        idx = self.lookup.get(target)
        if idx is None: # Delegate to mounted routes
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

        result = None
        reroute = self.reroutes.get(target)
        if reroute is not None:
            result = reroute(**argdict)
            if result is not None:
                log.debug('Rerouting URL for route %r to %r', target, result)
        if result is None:
            # FIXME: better error handling/reporting
            result = template % argdict

        if kwargs:
            for name, value in kwargs.items():
                if value is None:
                    del kwargs[name]
            if kwargs:
                return result + '?' + urlencode(kwargs)

        return result

    def match(self, path, **kwargs):
        """Find the route matching the given path.
        
        :param path: the requested path
        :param kwargs: any keyword arguments that should be passed to the
                       target function
        :return: a tuple of the form ``(function, params)``
        """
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
                log.debug('Looking up %r in mount from %r with prefix %r',
                          path, relpath(routing.filename), prefix)
                target, params = routing.match(path[len(prefix):])
                if target is not None:
                    return target, params

        return None, None

    @classmethod
    def load(cls, file):
        """Load routes from the given file.
        
        :param file: the file to load from, either a path or a file-like
                     object
        """
        if isinstance(file, basestring):
            fileobj = open(file, 'U')
            try:
                routing = cls(filename=file)._parse(fileobj)
            finally:
                fileobj.close()
        else:
            routing = cls(filename=getattr(file, 'name', None))._parse(file)
        if routing.filename:
            watch_file(routing.filename)
        return routing

    def mount(self, routing, prefix=''):
        """Mount an other routing, optionally under a specific prefix.
        
        Path matching and URL generation is recursively delegated to all
        mounted routing objects when the top routing contains no matching
        route.
        
        :param routing: filename or `Routing` object
        :param prefix: optional path prefix
        """
        if isinstance(routing, basestring):
            routing = Routing.load(routing)
        self.mounts.append((prefix, routing))
        return self

    def override(self, routing):
        """Override the current routing with an other one.
        
        Any overlapping routes defined in the new routing will take preference
        over the equivalent routes in the current routing.
        
        :param routing: filename or `Routing` object
        """
        if isinstance(routing, basestring):
            routing = Routing.load(routing)
        old = Routing(self.filename)
        old.routes = self.routes
        old.lookup = self.lookup
        old.mounts = self.mounts
        self.filename = routing.filename
        self.routes = routing.routes
        self.lookup = routing.lookup
        self.mounts = routing.mounts
        self.mount(old)

    def reroute(self, target, func):
        """Intercept URL generation requests for the specified route and use
        the result of calling the given function, instead of the path the
        route was configured with.

        This can be used for shifting all generated URLs to a different host.
        For example, you can set up a static media route to point to one or
        more domains that should actually serve the static files.

        :param target: the name or target function of the route
        :param func: the function to delegate to for URL generation; this
                     function should expect the route variables as keyword
                     arguments and return the corresponding URL as a string
        """
        self.reroutes[target] = func

    _ROUTE_RE = re.compile(r'(?:(?P<name>\w+):)?\s*(?P<path>/\S*)?'
                           r'(?:\s*->\s*(?P<target>[\w.:]+)$)?')
    _DEFAULT_RE = re.compile(r'\s+(?P<name>\w+)\s+=\s*(?P<value>.*)\s*$')
    def _parse(self, fileobj, match_route=_ROUTE_RE.match,
               match_default=_DEFAULT_RE.match):
        route = None
        subst = app.config.copy()
        if hasattr(fileobj, 'name'):
            subst['here'] = os.path.abspath(os.path.dirname(fileobj.name))
        for line in fileobj:
            line = line.rstrip('\n')
            if line and not line.lstrip().startswith('#'):
                if route:
                    match = match_default(line)
                    if match:
                        name, value = match.group(1, 2)
                        value = eval(value)
                        if isinstance(value, basestring):
                            try:
                                route[3][name] = value % subst
                            except KeyError, e:
                                log.warn('Parameter %r of route %r references '
                                         'undefined configuration option %r',
                                         name, route[2], e.args[0])
                        else:
                            route[3][name] = value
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
                return import_string(target)
            except (AttributeError, ImportError), e:
                log.error('Could not resolve %r: %s', target, e, exc_info=True)
                return None
        return target


def abs_url(path, scheme=None, host=None):
    """Turn a relative path into an absolute URL, taking the URL scheme and
    the host name used for the request into account.
    
    :param path: the relative URL
    :param scheme: optional URL scheme (such as ``http`` or ``https``) to use
                   instead of the current scheme
    :param host: optional host (name and port) to use instead of the current
                 host
    :return: an absolute URL
    :rtype: ``basestring``
    """
    url = app.ctxt.request.relative_url(path)
    if scheme or host:
        parts = list(urlsplit(url))
        if scheme:
            parts[0] = scheme
        if host:
            parts[1] = host
        url = urlunsplit(parts)
    return url


def path_to(target, *args, **kwargs):
    """Generate a URL to the given target.
    
    The target is identified either by the name of the route (as a string), or
    by the handler function.
    
    Any additional arguments are substited into the route path. Remaining
    keyword arguments are added as query string parameters.
    
    :param target: the name or target function of the route
    :param args: any positional arguments
    :param kwargs: any keyword arguments
    """
    retval = app.routing.generate(target, *args, **kwargs)
    if retval is None:
        raise ValueError('No route for target %r' % target)
    return retval


def redirect_to(target, *args, **kwargs):
    """Send a redirect to the specified target URL.
    
    The exact behavior of this function depends on how the target is specified:
    
    If the `target` parameter is a string, and that string is an absolute URL
    (including scheme and host name), it will will be used as-is. If the URL
    is relative (i.e. it doesn't start with ``http://`` or ``https://``) but it
    does start with a slash, it is made absolute by adding scheme and host
    name. In both cases any additional positional arguments are ignored.
    
    If `target` is not a string, or a string that does not start with a slash,
    it is first processed by the `path_to` function, which in turn delegates
    to `Routing.generate`.
    
    In all cases, any keyword arguments are added to the final target URL as
    query string parameters.
    
    This function raises an HTTP redirection exception, meaning that it will
    immediately break out from the code calling it and send the redirection
    response to the client.
    
    :param target: the target to redirect to, which can be either an absolute
                   or a server relative URL, the name of a route, or the
                   function that handles a route
    :param args: only for routing-based targets, additional positional
                 arguments are added to the target URL as path segments
    :param kwargs: any keyword arguments are added to the target URL as
                   query string parameters
    """
    args_processed = False
    if isinstance(target, basestring):
        if not (target.startswith('http://') or target.startswith('https://')):
            if not target.startswith('/'):
                target = path_to(target, *args, **kwargs)
                args_processed = True
            target = abs_url(target)
    else:
        target = abs_url(path_to(target, *args, **kwargs))
        args_processed = True

    if not args_processed and kwargs:
        for name, value in kwargs.items():
            if value is None:
                del kwargs[name]
        if kwargs:
            target += ['?', '&'][int('?' in target)] + urlencode(kwargs)

    log.debug('Redirect to %r', target)
    raise HTTPMovedPermanently(headers=[('Location', str(target))]).exception


def redirect(request, response, target):
    """Request handler that redirects to a specific URL.
    
    :param request: the ``Request`` object
    :param response: the ``Response`` object
    :param target: the target to redirect to, same as the ``target`` parameter
                   of the `redirect_to` function.
    """
    return redirect_to(target)


def delegate(request, response, application, path='', environ=None):
    """Request handler that can delegate request handling to a given WSGI
    application.
    
    :param request: the ``Request`` object
    :param response: the ``Response`` object
    :param application: a callable object or a string of the form
                        ``package.module:attrname`` that defines where to
                        import the application from
    :param path: the part of the URL that should be considered the
                 ``PATH_INFO`` of the target application
    :param environ: a dictionary containing variables that should be set for
                    the WSGI environ of the application, potentially
                    overwriting already existing values
    """
    if isinstance(application, basestring):
        application = import_string(application)
    log.debug('Delegate to WSGI application %r', application)

    if environ:
        request.environ.update(environ)
    while path != request.path_info:
        request.path_info_pop()

    status, headers, app_iter = request.call_application(application)
    response.status_int = status
    response.headers = headers
    return app_iter
