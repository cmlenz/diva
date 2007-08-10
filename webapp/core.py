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

"""Implementation of the main application object that sets up the application
environment and dispatches requests to individual controllers.
"""

from itertools import chain
import keyword
import logging
from mimetypes import MimeTypes
import os
from pkg_resources import get_distribution, resource_filename, working_set
import sys

from genshi.filters.i18n import Translator
from genshi.template import TemplateLoader
from paste.httpexceptions import HTTPFound, HTTPNotFound, HTTPSeeOther
from paste.registry import Registry
from paste.wsgiwrappers import WSGIRequest, WSGIResponse

from webapp.database import bind_engine, db, get_engine, txn_filter
from webapp.http import caching_filter, request, response, filters
from webapp.i18n import l10n_filter, translations
from webapp.forms import form_filter
from webapp.routing import Routing, routing
from webapp.session import session_filter
from webapp.templating import serialization_filter, template_filter
from webapp.ui.chrome import chrome_filter
from webapp.utils import get_decorated_function

__all__ = ['Application']
__docformat__ = 'restructuredtext en'

log = logging.getLogger('webapp.core')

RESERVED_NAMES = keyword.kwlist + __builtins__.keys()


class Application(object):
    """WSGI application object that handles a specific project."""

    def __init__(self, config, package=None, database='sqlite:///:memory:',
                 routing=None, templates_dir=None, locales_dir=None, parts='',
                 **kwargs):
        """Initialize the application.
        
        :param config: the global configuration dictionary
        :param package: the package name of the web application
        :param database: the database connection URI
        :param routing: the path to an extra routing configuration file
        :param templates_dir: the path to the application templates directory
        :param locales_dir: the path to the application localizations
        :param parts: comma-separated list of part names that should be enabled
        
        Additional keyword arguments are merged into the configuration
        dictionary.
        """
        self.config = config
        self.config.update(kwargs)
        self.package = package
        self.database = database
        self.routing_cfg = routing
        self.locales_dir = locales_dir
        self.parts = [part.strip() for part in parts.split(',')]
        if not templates_dir:
            templates_dir = resource_filename(package, 'templates')
        self.templates_dir = templates_dir
        self._engine = self._mime_types = self._parts = self._routing = None
        self._templates = None
        log.debug('Started application %r', self.distribution)

    @property
    def db_engine(self):
        """The database engine."""
        if self._engine is None and self.database:
            self._engine = get_engine(self.database)
        return self._engine

    @property
    def mime_types(self):
        """The MIME types database."""
        if self._mime_types is None:
            filenames = filter(None, [
                resource_filename(__name__, 'config/mime.types'),
                self.config.get('mime_types')
            ])
            self._mime_types = MimeTypes(filenames)
        return self._mime_types

    @property
    def routing(self):
        """The URL routing."""
        if self._routing is None:
            if self.routing_cfg:
                self._routing = Routing.load(self.routing_cfg)
            else:
                self._routing = Routing()
            def mount(path, prefix=''):
                if os.path.isfile(path):
                    self._routing.mount(path, prefix=prefix)
            mount(resource_filename(self.package, 'routing.cfg'))
            mount(resource_filename(__name__, 'config/routing.cfg'))
        return self._routing

    @property
    def templates(self):
        """The template loader."""
        if self._templates is None:
            pth = [self.templates_dir, resource_filename(__name__, 'templates')]
            for name in self.parts:
                for entry_point in self._entry_points('templates', name):
                    pth.append(resource_filename(entry_point.module_name,
                                                 '.'.join(entry_point.attrs)))
            pth = filter(None, pth)

            template_loaded = None
            if self.locales_dir:
                def template_loaded(tmpl):
                    tmpl.filters.insert(0, Translator(translations.ugettext))

            self._templates = TemplateLoader(pth, auto_reload=True,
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
        self._prepare(environ)
        try:
            # Set up the chain of request processors and invoke the first element
            # in the chain; the actual controller function is always the last
            # element on the chain
            filter_chain = chain(filters, [self._dispatch])
            response.content = filter_chain.next()(request._current_obj(),
                                                   response._current_obj(),
                                                   filter_chain)
            status, headers, output = response.wsgi_response()

            # Send the response
            start_response(status, headers)
            for chunk in output:
                yield chunk

            self._cleanup(environ)

        except:
            self._cleanup(environ)
            raise

    def _entry_points(self, group, name=None):
        for entry_point in working_set.iter_entry_points('webapp.%s' % group,
                                                         name=name):
            yield entry_point

    def _prepare(self, environ):
        from webapp import app, config, log
        from webapp.errors import error_filter
        from webapp.security import authn_filter

        registry = environ.setdefault('paste.registry', Registry())
        registry.prepare()
        registry.register(app, self)
        registry.register(config, self.config)
        registry.register(db, bind_engine(self.db_engine))
        registry.register(log, logging.getLogger(self.package))

        WSGIRequest.defaults['charset'] = 'utf-8'

        if 'REQUEST_METHOD' in environ:
            # Register request-local proxy variables
            registry.register(request, WSGIRequest(environ))
            registry.register(response, WSGIResponse(environ))
            registry.register(routing, self.routing)
            registry.register(filters, [
                template_filter, # Setup template loader and filters
                error_filter, # Catch exceptions and display error page
                serialization_filter, # Serialize template output
                chrome_filter, # Add style and script resources
                l10n_filter, # Perform localization
                caching_filter, # Apply cache-control headers
                txn_filter, # Commit/rollback transactions
                session_filter, # Database-backed sessions
                form_filter, # Automatic CSRF protection
                authn_filter, # Handle form-based or external authentication
            ])

    def _dispatch(self, request, response, chain):
        """Dispatch the request to the controller function match by the routing
        configuration.
        
        :param request: the request object
        :param response: the response object
        :param chain: the iterator over the request processing chain
        :return: the response object
        """
        __traceback_hide__ = 'before_and_this'

        # Try matching the request to a controller
        function, params = self.routing.match(request.path_info)
        if not function:
            raise HTTPNotFound()

        # Populate the controller function parameters from the dynamic parts of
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

        # Invoke the controller function
        return function(request, response, **kwargs)

    def _cleanup(self, environ):
        registry = environ.pop('paste.registry', None)
        if registry:
            registry.cleanup()

    @property
    def distribution(self):
        try:
            return get_distribution(self.package)
        except:
            log.error('Failed to get application distribution', exc_info=True)
            return None
