# -*- coding: utf-8 -*-
#
# Copyright (C) 2007-2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

"""Implementation of the main application object that sets up the application
environment and dispatches requests to individual handlers.
"""

import __builtin__
from ConfigParser import RawConfigParser
from itertools import chain
import keyword
import logging
from mimetypes import MimeTypes
import os
try:
    from pkg_resources import resource_filename
except ImportError:
    resource_filename = None
try:
    from threading import local, Lock
except ImportError:
    from dummy_threading import local, Lock

from diva.routing import Routing, redirect_to
from diva.server import watch_file
from diva.util import any, builtin_resource, distinct, \
                      get_decorated_function, import_string, parse_bool
from webob import Request, Response
from webob.exc import HTTPNotFound


__all__ = ['Application']
__docformat__ = 'restructuredtext en'

log = logging.getLogger('diva.core')

Response.default_content_type = 'text/plain'


class Application(object):
    """WSGI application object that handles a specific project."""

    _instance = None
    ctxt = local() #: Thread-local context data
    package = None

    def __init__(self, routing=None, template_dirs=None, locale_dir=None,
                 **kwargs):
        """Initialize the application.

        :param routing: the path to an extra routing configuration file
        :param template_dirs: the template search path for the application
        :param locale_dir: the path to the application localizations

        Additional keyword arguments are merged into the configuration
        dictionary.
        """
        Application._instance = self
        self._initialized = False
        self._init_lock = Lock()
        self.config = kwargs
        self.routing_cfg = routing
        self.locale_dir = locale_dir
        self.template_dirs = template_dirs
        self._mime_types = self._routing = None
        self._templates = None

    def init(self):
        """Subclasses should override this method instead of `__init__` to
        perform any initialization that may be needed after instantiation.
        This method is called directly before the first request is handled.
        
        The default implementation is empty.
        """

    @classmethod
    def configure(cls, filename, section='app', **kwargs):
        """Initialize the application based on a configuration file.

        The configuration file is expected to be in INI-style format, it is
        parsed using the Python ``ConfigParser`` module.

        The section name defaults to "app", but any other name can be used by
        providing the `section` parameter.

        Additional keyword arguments get merged into the configuration,
        potentially overwriting options read from the configuration file.

        :param filename: path to the configuration file
        :param section: name of the config section
        :param kwargs: additional configuration options
        :return: the `Application` instance
        """
        parser = RawConfigParser()
        watch_file(filename)
        parser.read(filename)
        options = dict(parser.items(section))
        options.update(kwargs)
        return cls(**options)

    @classmethod
    def create(cls, global_config, **local_config):
        """Factory function that is compatible with the PasteDeploy
        specification for WSGI applications.
        """
        app_class = local_config.get('class', cls)
        if isinstance(app_class, basestring):
            app_class = import_string(app_class)
        kwargs = global_config.copy()
        kwargs.update(local_config)
        return app_class(**kwargs)

    @property
    def mime_types(self):
        """The MIME types database.
        
        :type: MimeTypes
        """
        if self._mime_types is None:
            filenames = filter(None, [
                builtin_resource('conf/mime.types'),
                self.config.get('mime_types')
            ])
            self._mime_types = MimeTypes(filenames)
            for filename in filenames:
                watch_file(filename)
        return self._mime_types

    @property
    def routing(self):
        """The URL routing.

        :type: `Routing`
        """
        if self._routing is None:
            if self.package and not self.routing_cfg:
                self.routing_cfg = resource_filename(self.package,
                                                     'conf/routing.cfg')
            if self.routing_cfg:
                if not isinstance(self.routing_cfg, Routing):
                    self._routing = Routing.load(self.routing_cfg)
                else:
                    self._routing = self.routing_cfg
            else:
                self._routing = Routing()
            self._routing.mount(builtin_resource('conf/routing.cfg'),
                                prefix='')
        return self._routing

    @property
    def templates(self):
        """The template loader.

        :type: `TemplateLoader`
        """
        if self._templates is None:
            if not self.template_dirs:
                self.template_dirs = []
            if self.package:
                self.template_dirs.append(
                    resource_filename(self.package, 'templates')
                )
            path = filter(None, self.template_dirs + [
                builtin_resource('templates')
            ])

            template_loaded = None
            if self.locale_dir:
                from diva.i18n import gettext
                from genshi.filters.i18n import Translator
                def template_loaded(tmpl):
                    tmpl.filters.insert(0, Translator(gettext))

            from genshi.template import TemplateLoader
            self._templates = TemplateLoader(path, callback=template_loaded,
                auto_reload = parse_bool(
                    self.config.get('reload_templates', True)
                ),
                variable_lookup = self.config.get('template_errors', 'strict')
            )
        return self._templates

    def __call__(self, environ, start_response):
        """Called by the WSGI server (or middleware) to make the application
        process a specific HTTP request.

        :param environ: the WSGI environment dictionary
        :param start_response: function to call to start the response
        """
        try:
            log.debug('Handle %s request to %s', environ['REQUEST_METHOD'],
                      environ['PATH_INFO'])
            self._maybe_init()
            self.prepare(environ)
            try:
                response = self.ctxt.response
                # Hack needed to preserve the value of the Content-Length
                # header, potentially set by a handler or filter
                del response.body

                # Set up the chain of request processors and invoke the first
                # element in the chain; the actual handler function is
                # always the last element on the chain
                filter_chain = chain(self.ctxt.filters, [self._dispatch])
                output = filter_chain.next()(self.ctxt.request, response,
                                             filter_chain)

                if isinstance(output, unicode):
                    response.unicode_body = output
                elif isinstance(output, str):
                    response.body = output
                else:
                    response.app_iter = output
                return response(environ, start_response)
            finally:
                self.cleanup(environ)

        except Exception, e:
            log.exception(e)
            raise

    # Overridable methods

    def cleanup(self, environ):
        """Called after a request has been processed (successfully or not).

        :param environ: the WSGI environment dictionary
        """
        if environ['wsgi.multithread']:
            # Clear any thread-local context attributes
            for attrname in dir(self.ctxt):
                if not attrname.startswith('__'):
                    delattr(self.ctxt, attrname)

    def prepare(self, environ):
        """Called before processing a request.

        :param environ: the WSGI environment dictionary
        """
        if not environ['wsgi.multithread']:
            # Work around an issue with `threading.local` in some environments
            # that are not actually multithreaded (such as App Engine)
            from dummy_threading import local
            self.ctxt = local()

        # Register request-local proxy variables
        self.ctxt.environ = environ
        self.ctxt.request = Request(environ, charset='utf-8')
        self.ctxt.response = Response()
        self.ctxt.filters = self._prepare_filters(environ)

    def get_filters(self, environ):
        """Return the list of request filters for the given request.
        
        :param environ: the WSGI environment dictionary
        :return: list of filters to apply
        :rtype: `list`
        """
        from diva.errors import error_filter
        from diva.http import caching_filter
        from diva.forms import form_filter
        from diva.i18n import l10n_filter
        from diva.session import session_filter
        from diva.templating import template_filter

        return [
            caching_filter,     # Apply cache-control headers
            error_filter,       # Catch exceptions and display error page
            session_filter,     # Enable cookie-based session state
            template_filter,    # Serialize template output
            l10n_filter,        # Perform localization
            form_filter,        # Automatic CSRF protection
        ]

    # Internal methods

    def _dispatch(self, request, response, chain=None):
        """Dispatch the request to the handler function matched by the routing
        configuration.

        :param request: the request object
        :param response: the response object
        :param chain: the iterator over the request processing chain
        :return: the response object
        """
        __traceback_hide__ = 'before_and_this'

        # Map the request to a handler function
        function, params = self.routing.match(request.path_info)
        if not function:
            # Check if trailing slash is missing from the URL, and if so,
            # redirect
            if not request.path_info.endswith('/') and \
                    self.routing.match(request.path_info + '/')[0]:
                redirect_to(request.path_info + '/')
            raise HTTPNotFound().exception

        # Populate the handler function parameters from the dynamic parts of
        # the path and any provided query string parameters
        kwargs = {}
        handler = get_decorated_function(function)
        argc = handler.func_code.co_argcount
        kwargc = 0
        if handler.func_defaults is not None:
            kwargc = len(handler.func_defaults)
        for varname in handler.func_code.co_varnames[:argc]:
            param = varname
            if varname.endswith('_') and varname[:-1] in keyword.kwlist:
                param = param[:-1]
            if param in params:
                kwargs[varname] = params[param]

        # Invoke the handler
        return function(request, response, **kwargs)

    def _maybe_init(self):
        """Initialize the application before the first request is handled."""
        self._init_lock.acquire()
        try:
            if not self._initialized:
                self.init()
                self._initialized = True
                log.debug('Started application %r', self)
        finally:
            self._init_lock.release()

    def _prepare_filters(self, environ):
        """Prepare the list of request filters that should be applied to the
        given WSGI request.
        
        :param: the WSGI environ dictionary
        :return: a list of filters
        :rtype: `list`
        """
        # Assemble the list of request filters to apply
        filters = self.get_filters(environ)
        def _collect_filters(cls):
            for base in cls.__bases__:
                if base is Application or base is ApplicationMixIn:
                    continue
                if issubclass(base, ApplicationMixIn):
                    filters.extend(base.contribute_filters(self))
                if base.__bases__:
                    _collect_filters(base)
        _collect_filters(type(self))
        filters = list(distinct(filters))

        def _compare_filters(f1, f2):
            if any(x for x in getattr(f2, 'requires', ()) if
                   x == getattr(f1, 'provides', '')):
                return -1 # filter2 requires filter1
            if any(x for x in getattr(f1, 'requires', ()) if
                   x == getattr(f2, 'provides', '')):
                return 1 # filter1 requires filter2
            return 0
        filters.sort(_compare_filters)

        log.debug('Applying request filters %r', [f.__name__ for f in filters])
        return filters


class ApplicationMixIn(object):
    """Abstract base for classes that add functionality at the application
    level.
    """

    def contribute_filters(self):
        """Return a set of request filters that should be applied in addition
        to the default filters.

        :return: the set of filter functions
        :rtype: ``iterable``
        """
        return []


def register_filter(provides, requires=()):
    """Decorator for registering a request filter.

    Request filter registration is used to determine the appropriate order for
    request filters based on their dependencies.

    :param provides: a string identifying the service provided by the filter
    :param requires: a string, or a sequence of strings, identifying services
                     this filter depends on for proper operation
    """
    if not isinstance(requires, (list, tuple)):
        requires = (requires,)

    def decorate(func):
        func.requires = tuple(requires)
        func.provides = provides
        return func

    return decorate
