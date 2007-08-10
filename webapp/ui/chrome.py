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

from paste.registry import StackedObjectProxy

from genshi import Stream
from genshi.core import END, TEXT
from genshi.builder import tag

from webapp.http import response

__all__ = ['add_link', 'add_script', 'add_stylesheet']
__docformat__ = 'restructuredtext en'

info = StackedObjectProxy(None, name='Chrome data')
"""A dictionary containing chrome data, such as links to script files and
style sheets.
"""

def add_link(rel, href, mimetype=None, title=None):
    """Add a link to the chrome info so that it gets add as <link> element in
    the <head> of the generated HTML.
    """
    linkid = '%s:%s' % (rel, href)
    linkset = info.setdefault('linkset', set())
    if linkid in linkset:
        return # Already added that link
    info.setdefault('links', []).append(
        tag.link(href=href, rel=rel, title=title, type=mimetype,
                 class_=classname)
    )
    linkset.add(linkid)

def add_stylesheet(filename_or_string, embed=False, mimetype='text/css',
                   title=None):
    """Add a link to a style sheet to the chrome info so that it gets included
    in the generated HTML page.
    """
    if embed:
        styleset = info.setdefault('scriptset', set())
        if filename_or_string in styleset:
            return False # Already added that script
        info.setdefault('styles', []).append(
            tag.style(type=mimetype)(filename_or_string)
        )
        styleset.add(filename_or_string)
    else:
        href = filename_or_string
        if not href.startswith('http'):
            href = url_for('/media/%s' % href)
        add_link('stylesheet', href, mimetype=mimetype, title=title)

def add_script(filename_or_string, embed=False, mimetype='text/javascript'):
    """Add a reference to an external javascript file or a script snippet to
    the template.
    """
    scriptset = info.setdefault('scriptset', set())
    if filename_or_string in scriptset:
        return False # Already added that script

    if embed:
        script = tag.script(type=mimetype)(filename_or_string)
    else:
        src = filename_or_string
        if not src.startswith('http'):
            href = url_for('/media/scripts/%s' % href)
        script = tag.script(src=src, type=mimetype)

    info.setdefault('scripts', []).append(script)
    scriptset.add(filename_or_string)

def chrome_filter(request, response, chain):
    request.environ['paste.registry'].register(info, {})
    stream = chain.next()(request, response, chain)
    if not isinstance(stream, Stream):
        return stream

    def _add_chrome(stream):
        for kind, data, pos in stream:
            if kind is END:
                if data.localname == 'head':
                    for name in ['links', 'scripts', 'styles']:
                        for item in info.pop(name, []):
                            for event in item.generate():
                                yield event
                    yield TEXT, '\n', None
                elif data.localname == 'body':
                    for name in ['scripts', 'styles']:
                        for item in info.get(name, []):
                            for event in item.generate():
                                yield event
            yield kind, data, pos

    return stream | _add_chrome
