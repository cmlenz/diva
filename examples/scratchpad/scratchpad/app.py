#!/usr/bin/env python
# -*- coding: utf-8 -*-

from datetime import datetime
import logging
import os
from StringIO import StringIO

from diva import app
from diva.core import Application
from diva.forms import Form, TextValidator
from diva.http import abort, caching, match
from diva.routing import redirect_to
from diva.templating import output, render
from genshi import HTML
from pkg_resources import resource_filename
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_all_lexers, get_lexer_by_name
from pygments.styles import get_all_styles, get_style_by_name
from pygments.util import ClassNotFound
from whoosh import index as whoosh

from scratchpad.highlight import PygmentsHighlighter
from scratchpad.prefs import Preferences
from scratchpad.search import add_snippet, get_snippet, list_index, \
                              search_index, schema
from scratchpad.spam import is_spam

log = logging.getLogger('scratchpad.app')


class Scratchpad(Application):
    package = 'scratchpad'

    def __init__(self, idx_path=None, **kwargs):
        basedir = os.path.dirname(__file__)
        super(Scratchpad, self).__init__(**kwargs)
        self.config['idx_path'] = idx_path

    def idx(self):
        if not hasattr(self.ctxt, 'idx'):
            idx_path = self.config['idx_path']
            if not whoosh.exists_in(idx_path):
                log.debug('Creating new Whoosh index at %s',
                          os.path.abspath(idx_path))
                self.ctxt.idx = whoosh.create_in(idx_path, schema)
            else:
                log.debug('Using Whoosh index at %s', os.path.abspath(idx_path))
                self.ctxt.idx = whoosh.open_dir(idx_path)
        return self.ctxt.idx
    idx = property(idx)


@output('index.html')
def index(request, response):
    return render(snippets=list_index(app.idx))


@output('by_author.html')
def by_author(request, response, name=None):
    return render(query='author:%s' % name, author=name,
                  snippets=list_index(app.idx, author=name))


@output('by_language.html')
def by_language(request, response, name=None):
    try:
        lexer = get_lexer_by_name(name)
    except ClassNotFound:
        abort(404)
    return render(query='language:%s' % lexer.aliases[0], lexer=lexer,
                  snippets=list_index(app.idx, language=name))


@output('search.html')
def search(request, response):
    query = request.GET['q']
    snippets = []
    return render(query=query, snippets=search_index(app.idx, query, limit=15))


class SnippetForm(Form):
    title = TextValidator(required=True)
    author = TextValidator()
    type = TextValidator(required=True)
    content = TextValidator(required=True)
    description = TextValidator()


@output('post.html')
def post(request, response):
    prefs = Preferences(request)
    form = SnippetForm()

    if request.method == 'POST':
        if 'cancel' in request.POST:
            return redirect_to(index)

        if form.validate(request.POST):
            if not is_spam(request, form['author'], form['title'],
                           form['description'], form['content']):
                uid = add_snippet(app.idx, **form.data)
                if form['author'] != prefs.author:
                    log.debug('Setting author cookie to %r', form['author'])
                    response.set_cookie('author', form['author'],
                                        max_age=14*24*60*60) # 2 weeks
                if form['type'] != prefs.type:
                    log.debug('Setting type cookie to %r', form['type'])
                    response.set_cookie('type', form['type'],
                                        max_age=14*24*60*60) # 2 weeks
                return redirect_to(view, uid)
            else:
                form.errors[None] = 'Sorry, I think what you\'ve posted may ' \
                                    'be spam.'

    return render(
        errors = form.errors,
        lexers = sorted(get_all_lexers()),
        prefs = prefs
    )


@caching(vary_on=['Cookie'])
@output('view.html')
def view(request, response, uid):
    snippet = get_snippet(app.idx, uid) or abort(404)
    prefs = Preferences(request)
    if 'rev' in snippet:
        match(etag=','.join([str(snippet['rev']), prefs.style,
                             str(prefs.tab_width)]))

    content = snippet['content'].expandtabs(prefs.tab_width)
    lexer = get_lexer_by_name(snippet['language'].split()[0])
    formatter = HtmlFormatter(linenos=True)
    buf = StringIO()
    formatter.format(lexer.get_tokens(content), buf)

    return render(
        query = 'uid:%s' % uid,
        snippet = snippet,
        prefs = Preferences(request),
        highlighted = HTML(buf.getvalue()),
        styles = get_all_styles()
    )


@output(encoding='utf-8')
def download(request, response, uid):
    snippet = get_snippet(app.idx, uid) or abort(404)
    lexer = get_lexer_by_name(snippet['language'])
    extensions = [n.lstrip('*') for n in lexer.filenames if n.startswith('*.')]
    if extensions:
        extension = extensions[0]
    else:
        extension = '.txt'
    match(etag=str(snippet['rev']))
    response.content_type = str(snippet.type)
    response.headers['Content-Disposition'] = str(
        'attachment;filename=%s%s' % (uid, extension)
    )
    return snippet.content


@caching(max_age=3600, vary_on=['Cookie'])
@output(mimetype='text/css', encoding='utf-8')
def style(request, response, name):
    try:
        style = get_style_by_name(name)
    except ClassNotFound:
        abort(404)
    parts = style.__module__.split('.')
    filename = resource_filename('.'.join(parts[:-1]), parts[-1] + '.py')
    match(last_modified=os.path.getmtime(filename))
    return HtmlFormatter(style=style).get_style_defs(
        '.highlight pre'
    )


if __name__ == '__main__':
    from diva.server import main
    main(Scratchpad(
        csrf_protection = False,
        debug = True,
        doctype = 'html5',
        idx_path = 'index',
        locale = 'en_GB',
        timezone = 'UTC'
    ))
