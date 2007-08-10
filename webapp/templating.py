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

"""Helpers for templating and output serialization using the Genshi template
engine.
"""

from datetime import date, datetime, time, timedelta
from itertools import groupby
import logging
from operator import attrgetter, itemgetter

from genshi import Stream, HTML, XML
from genshi.filters import HTMLSanitizer
from genshi.output import encode, get_serializer
from genshi.template import Context, TemplateNotFound
from paste.registry import StackedObjectProxy

from webapp import app, config
from webapp.http import abort, request, response
from webapp.i18n import locale, gettext, ngettext
from webapp.routing import path_to
from webapp.utils import decorator, relpath
from webapp.ui.notification import flash
from webapp.ui.helpers import classes, group, separated, truncate

__all__ = ['output', 'render']
__docformat__ = 'restructuredtext en'

log = logging.getLogger('webapp.templating')

context = StackedObjectProxy(None, name='Template context')
"""The current template context. This is only available in the scope of a
request, after the `render` function has been called."""

serializer = StackedObjectProxy(None, name='Template serializer')
"""The serializer instance that should be used to serialize the template
stream."""

template = StackedObjectProxy(None, name='Template')
"""The current template. This is only available in the scope of a request."""

def output(templatename=None, method=None, mimetype=None, encoding=None,
           **options):
    """Controller decorator to specify template and output serialization.
    
    :param templatename: the name of the template file
    :param method: the serialization method (one of "xml", "xhtml", "html", or
                   "text")
    :param mimetype: the content-type of the generated output
    :param encoding: the encoding (character set) of the generated output
    """
    def decorate(func):

        @decorator(func)
        def wrapper(*args, **kwargs):
            __traceback_hide__ = True
            method_, mimetype_, encoding_ = method, mimetype, encoding
            registry = request.environ['paste.registry']

            if templatename:
                registry.register(template, app.templates.load(templatename))

            stream = func(*args, **kwargs)
            if not isinstance(stream, Stream):
                return stream

            if mimetype_ is None:
                mimetype_, encoding_ = app.mime_types.guess_type(template.filename)
                if encoding is not None:
                    encoding_ = encoding
            if mimetype_ is None:
                mimetype_ = 'text/plain'
            if encoding_ is None:
                encoding_ = 'utf-8'
            if method_ is None:
                method_ = {
                    'text/html': 'html',
                    'application/xhtml+xml': 'xhtml',
                    'text/plain': 'plain'
                }.get(mimetype_, 'xml')

            response.headers['Content-Type'] = '%s;charset=%s' % (mimetype_,
                                                                  encoding_)
            registry.register(serializer, get_serializer(method_, **options))
            return stream

        return wrapper
    return decorate

defaults = {
    # proxy objects
    'app': app,
    'config': config,
    'request': request,
    'locale': locale,

    # helper functions
    'classes': classes,
    'flash': flash,
    'path_to': path_to,
    'separated': separated,
    'truncate': truncate,

    # translation
    '_': gettext,
    'gettext': gettext,
    'ngettext': ngettext,

    # functional tools
    'attrgetter': attrgetter,
    'group': group,
    'groupby': groupby,
    'itemgetter': itemgetter,

    # datetime
    'date': date,
    'datetime': datetime,
    'time': time,
    'timedelta': timedelta
}

def render(*args, **kwargs):
    """Render the data given as keyword arguments using the selected template.
    
    The template can be specified either by using the `output` decorator, or
    by passing the name of the template file as first argument to this function.
    
    Any keyword arguments are passed on into the template context. They will be
    available for use in templates, in addition to the various default data
    (such as the ``request`` and ``user`` objects).
    """
    registry = request.environ['paste.registry']

    if args:
        assert len(args) == 1, 'Expected one arg, but got %r' % (args,)
        registry.replace(template, app.templates.load(args[0]))

    log.debug('Render data %r', kwargs)
    ctxt = Context(**defaults)
    ctxt.push(kwargs)
    registry.register(context, ctxt)

    assert template, 'No template specified'
    log.debug('Render using template %r', relpath(template.filepath))
    return template.generate(ctxt)

def serialize(stream):
    charset = response.determine_charset()
    log.debug('Serialize using %r with encoding %s', serializer, charset)
    output = encode(serializer(stream), method=serializer, encoding=charset)
    response.headers['Content-Length'] = str(len(output))
    return output

def serialization_filter(request, response, chain):
    retval = chain.next()(request, response, chain)
    if not serializer:
        return retval
    return serialize(retval)

def template_filter(request, response, chain):
    if 'user' not in defaults: # kludge... only to avoid an import cycle
        from webapp.security import user
        defaults['user'] = user
    return chain.next()(request, response, chain)

@output()
def view(request, response, path):
    try:
        return render(path)
    except TemplateNotFound:
        abort(404)
