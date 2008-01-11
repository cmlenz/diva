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

from genshi import Stream
from genshi.input import HTML, XML
from genshi.output import encode, get_serializer
from genshi.template import Context, TemplateNotFound

from webapp import app
from webapp.http import abort
from webapp.i18n import gettext, ngettext
from webapp.routing import abs_url, path_to
from webapp.utils import decorator, relpath
from webapp.ui.notification import flash
from webapp.ui.helpers import classes, group, separated, truncate

__all__ = ['output', 'render']
__docformat__ = 'restructuredtext en'

log = logging.getLogger('webapp.templating')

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

            if templatename:
                app.ctxt.template = app.templates.load(templatename)

            stream = func(*args, **kwargs)
            is_stream = isinstance(stream, Stream)

            if is_stream and mimetype_ is None:
                mimetype_, encoding_ = app.mime_types.guess_type(
                    app.ctxt.template.filename
                )
                if encoding is not None:
                    encoding_ = encoding
            if mimetype_ is None:
                mimetype_ = 'text/plain'
            if encoding_ is None:
                encoding_ = 'utf-8'
            if is_stream and method_ is None:
                method_ = {
                    'text/html': 'html',
                    'application/xhtml+xml': 'xhtml',
                    'text/plain': 'plain'
                }.get(mimetype_, 'xml')

            app.ctxt.response.headers['Content-Type'] = \
                '%s;charset=%s' % (mimetype_, encoding_)
            if not is_stream:
                return stream

            if mimetype_ in ('text/html', 'application/xhtml+xml') \
                    and not app.ctxt.request.is_xhr:
                options.setdefault('doctype',
                                   app.config.get('doctype', 'html'))
            app.ctxt.serializer = get_serializer(method_, **options)
            return stream

        return wrapper
    return decorate

defaults = {
    'app': app,

    # helper functions
    'abs_url': abs_url,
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
    'timedelta': timedelta,

    'HTML': HTML,
    'XML': XML
}

def render(*args, **kwargs):
    """Render the data given as keyword arguments using the selected template.
    
    The template can be specified either by using the `output` decorator, or
    by passing the name of the template file as first argument to this function.
    
    Any keyword arguments are passed on into the template context. They will be
    available for use in templates, in addition to the various default data
    (such as the ``request`` and ``user`` objects).
    """
    if args:
        assert len(args) == 1, 'Expected one arg, but got %r' % (args,)
        app.ctxt.template = app.templates.load(args[0])

    kwargs.setdefault('request', app.ctxt.request)
    kwargs.setdefault('response', app.ctxt.response)

    log.debug('Render with variables %r', kwargs.keys())
    ctxt = Context(**defaults)
    ctxt.push(kwargs)
    app.ctxt.context = ctxt

    template = app.ctxt.template
    assert template, 'No template specified'
    log.debug('Render using template %r', relpath(template.filepath))
    return template.generate(ctxt)

def serialize(stream):
    if not isinstance(stream, Stream):
        return stream
    stream = Stream(list(stream))
    charset = app.ctxt.response.determine_charset()
    serializer = app.ctxt.serializer
    log.debug('Serialize using %r with encoding %s', serializer, charset)
    output = encode(serializer(stream), method=serializer, encoding=charset)
    app.ctxt.response.headers['Content-Length'] = str(len(output))
    return output

def template_filter(request, response, chain):
    return serialize(chain.next()(request, response, chain))

@output()
def view(request, response, path):
    try:
        if path.endswith('/'):
            path += 'index.html'
        return render(path)
    except TemplateNotFound:
        abort(404)
