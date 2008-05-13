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
from itertools import chain
import keyword
import logging
from mimetypes import MimeTypes
import os
try:
    from pkg_resources import resource_filename
except ImportError:
    resource_filename = None
from threading import local

from genshi.filters.i18n import Translator
from genshi.template import TemplateLoader
from webob import Request, Response

from webapp.errors import error_filter
from webapp.http import abort, caching_filter
from webapp.i18n import l10n_filter
from webapp.forms import form_filter
from webapp.routing import Routing, redirect_to
from webapp.server import watch_file
from webapp.templating import template_filter
from webapp.ui.chrome import chrome_filter
from webapp.utils import builtin_resource, get_decorated_function

__all__ = ['Application']
__docformat__ = 'restructuredtext en'

log = logging.getLogger('webapp.core')

RESERVED_NAMES = keyword.kwlist + dir(__builtin__)


class Application(object):
    """WSGI application object that handles a specific project."""

    _instance = None
    ctxt = local() #: Thread-local context data
    package = None

    def __init__(self, routing=None, templates_dir=None, locales_dir=None,
                 **kwargs):
        """Initialize the application.

        :param routing: the path to an extra routing configuration file
        :param templates_dir: the path to the application templates directory
        :param locales_dir: the path to the application localizations

        Additional keyword arguments are merged into the configuration
        dictionary.
        """
        Application._instance = self
        self.config = kwargs
        self.routing_cfg = routing
        self.locales_dir = locales_dir
        self.templates_dir = templates_dir
        self._mime_types = self._routing = None
        self._templates = None
        log.debug('Started application %r', self)

    @classmethod
    def create(cls, global_config, **local_config):
        """Factory function that is compatible with the PasteDeploy
        specification for WSGI applications.
        """
        app_class = local_config.get('class', cls)
        if isinstance(app_class, basestring):
            modname, clsname = app_class.split(':', 1)
            module = __import__(modname, {}, {}, [clsname])
            app_class = getattr(module, clsname)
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
                builtin_resource('config/mime.types'),
                self.config.get('mime_types')
            ])
            map(watch_file, filenames)
            self._mime_types = MimeTypes(filenames)
        return self._mime_types

    @property
    def routing(self):
        """The URL routing.

        :type: `Routing`
        """
        if self._routing is None:
            if self.package and not self.routing_cfg:
                self.routing_cfg = resource_filename(self.package,
                                                     'routing.cfg')
            if self.routing_cfg:
                self._routing = Routing.load(self.routing_cfg)
            else:
                self._routing = Routing()
            self._routing.mount(builtin_resource('config/routing.cfg'),
                                prefix='')
        return self._routing

    @property
    def templates(self):
        """The template loader.

        :type: `TemplateLoader`
        """
        if self._templates is None:
            if self.package and not self.templates_dir:
                self.templates_dir = resource_filename(self.package,
                                                       'templates')
            path = [
                self.templates_dir,
                builtin_resource('templates')
            ]
            path = filter(None, path)

            template_loaded = None
            if self.locales_dir:
                def template_loaded(tmpl):
                    translator = Translator(lambda *args, **kwargs:
                        self.ctxt.translations.ugettext(*args, **kwargs)
                    )
                    tmpl.filters.insert(0, translator)

            self._templates = TemplateLoader(path, auto_reload=True,
                                             variable_lookup='strict',
                                             callback=template_loaded)
        return self._templates

    def __call__(self, environ, start_response):
        """Called by the WSGI server (or middleware) to make the application
        process a specific HTTP request.

        :param environ: the WSGI environment dictionary
        :param start_response: function to call to start the response
        """
        log.debug('Handle %s request to %s', environ['REQUEST_METHOD'],
                  environ['PATH_INFO'])
        self.prepare(environ)
        try:
            # Set up the chain of request processors and invoke the first
            # element in the chain; the actual handler function is
            # always the last element on the chain
            filter_chain = chain(self.ctxt.filters, [self._dispatch])
            response = self.ctxt.response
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

    # Overridable methods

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
        self.ctxt.filters = self.get_filters(environ)

    def get_filters(self, environ):
        """Return the list of request filters for the given request.
        
        :param environ: the WSGI environment dictionary
        :return: list of filters to apply
        :rtype: `list`
        """
        return [
            error_filter,       # Catch exceptions and display error page
            template_filter,    # Serialize template output
            chrome_filter,      # Add style and script resources
            l10n_filter,        # Perform localization
            caching_filter,     # Apply cache-control headers
            form_filter,        # Automatic CSRF protection
        ]

    def cleanup(self, environ):
        """Called after a request has been processed (successfully or not).

        :param environ: the WSGI environment dictionary
        """
        if environ['wsgi.multithread']:
            # Clear any thread-local context attributes
            for attrname in dir(self.ctxt):
                if not attrname.startswith('__'):
                    delattr(self.ctxt, attrname)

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
                    self.routing.match(request.path_info + '/'):
                redirect_to(request.path_info + '/')
            abort(404)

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
            if varname.endswith('_') and varname[:-1] in RESERVED_NAMES:
                param = param[:-1]
            if param in params:
                kwargs[varname] = params[param]
            elif param in request.GET:
                kwargs[varname] = request.GET.getone(param)

        # Invoke the handler
        return function(request, response, **kwargs)
