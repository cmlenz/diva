#!/usr/bin/env python
# -*- coding: utf-8 -*-

from datetime import datetime
import logging
import os
from pkg_resources import resource_filename

from couchdb import Database
from couchdb.design import ViewDefinition
from couchdb.mapping import Document, Mapping, DictField, ListField, \
                            TextField, DateTimeField, ViewField
from diva import app
from diva.core import Application
from diva.forms import Form, TextValidator
from diva.http import abort, caching, match
from diva.routing import redirect_to
from diva.templating import output, render
from pygments.formatters.html import HtmlFormatter
from pygments.lexers import get_all_lexers, get_lexer_for_mimetype
from pygments.styles import get_all_styles, get_style_by_name
from pygments.util import ClassNotFound

from scratchpad.highlight import PygmentsHighlighter
from scratchpad.prefs import Preferences
from scratchpad.spam import is_spam

log = logging.getLogger('scratchpad.app')


class Scratchpad(Application):
    package = 'scratchpad'

    def __init__(self, **kwargs):
        super(Scratchpad, self).__init__(**kwargs)

        ViewDefinition.sync_many(self.db, [
            Snippet.by_author, Snippet.by_time, Snippet.by_type
        ])

    def db(self):
        if not hasattr(self.ctxt, 'db'):
            self.ctxt.db = Database(self.config.get('db_uri'))
        return self.ctxt.db
    db = property(db)


class Snippet(Document):
    title = TextField()
    author = TextField(default='anonymous')
    description = TextField(default='')
    time = DateTimeField()
    mimetype = TextField()
    content = TextField()
    ipaddr = TextField()

    comments = ListField(DictField(Mapping.build(
        author = TextField(default='anonymous'),
        content = TextField(),
        time = DateTimeField()
    )))

    by_author = ViewField('snippets', '''
        function(doc) {
          if (doc.author) {
            emit([doc.author, doc.time], {
              title: doc.title, author: doc.author, time: doc.time,
              mimetype: doc.mimetype, description: doc.description,
              num_comments: doc.comments ? doc.comments.length : 0
            });
          }
        }''')

    by_time = ViewField('snippets', '''
        function(doc) {
          emit([doc.time, doc.title], {
            title: doc.title, author: doc.author, time: doc.time,
            mimetype: doc.mimetype, description: doc.description,
            num_comments: doc.comments ? doc.comments.length : 0
          });
        }''')

    by_type = ViewField('snippets', '''
        function(doc) {
          emit([doc.mimetype, doc.time], {
            title: doc.title, author: doc.author, time: doc.time,
            mimetype: doc.mimetype, description: doc.description,
            num_comments: doc.comments ? doc.comments.length : 0
          });
        }''')


@output('index.html')
def index(request, response):
    return render(
        snippets = Snippet.by_time(app.db, descending=True, limit=15)
    )


@output('by_author.html')
def by_author(request, response, name=None):
    return render(
        author = name,
        snippets = Snippet.by_author(app.db, descending=True, limit=15)
                                    [(name, '9999'):(name,)]
    )


@output('by_type.html')
def by_type(request, response, mimetype=None):
    try:
        lexer = get_lexer_for_mimetype(mimetype)
    except ClassNotFound:
        abort(404)
    return render(
        lexer = lexer,
        snippets = Snippet.by_type(app.db, descending=True, limit=15)
                                  [(mimetype, '9999'):(mimetype,)]
    )


class SnippetForm(Form):
    title = TextValidator(required=True)
    author = TextValidator()
    description = TextValidator()
    mimetype = TextValidator(required=True)
    content = TextValidator(required=True)


@output('post.html')
def post(request, response):
    prefs = Preferences(request)
    form = SnippetForm()

    if request.method == 'POST':
        if 'cancel' in request.POST:
            return redirect_to(index)

        if form.validate(request.POST):
            snippet = Snippet(**form.data)
            if not is_spam(request, snippet.author, snippet.title,
                           snippet.description, snippet.content):
                snippet.time = datetime.utcnow()
                snippet.ipaddr = request.remote_addr
                snippet.store(app.db)
                if snippet.author != prefs.author:
                    log.debug('Setting author cookie to %r', snippet.author)
                    response.set_cookie('author', snippet.author,
                                        max_age=14*24*60*60) # 2 weeks
                if snippet.mimetype != prefs.mimetype:
                    log.debug('Setting mimetype cookie to %r', snippet.mimetype)
                    response.set_cookie('mimetype', snippet.mimetype,
                                        max_age=14*24*60*60) # 2 weeks
                return redirect_to(view, snippet.id)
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
def view(request, response, docid):
    snippet = Snippet.load(app.db, docid) or abort(404)
    prefs = Preferences(request)
    match(etag=','.join([snippet.rev, prefs.style, str(prefs.tab_width)]))
    return render(
        snippet = snippet,
        prefs = Preferences(request),
        pygments = PygmentsHighlighter(style=prefs.style),
        styles = get_all_styles()
    )


@output('comments.xml', mimetype='application/atom+xml')
def comment_feed(request, response, docid):
    snippet = Snippet.load(app.db, docid) or abort(404)
    match(etag=snippet.rev)
    return render(
        snippet = snippet
    )


class CommentForm(Form):
    author = TextValidator()
    content = TextValidator(required=True)


@output('comment.html')
def comment(request, response, docid):
    snippet = Snippet.load(app.db, docid) or abort(404)
    prefs = Preferences(request)
    form = CommentForm()
    preview = None

    if request.method == 'POST':
        if 'cancel' in request.POST:
            return redirect_to(view, snippet.id)

        if form.validate(request.POST) and 'preview' not in request.POST:
            snippet.comments.append(**form.data)
            comment = snippet.comments[-1]
            comment.time = datetime.utcnow()
            if not is_spam(request, comment.author, comment.content):
                snippet.store(app.db)
                if comment.author != prefs.author:
                    log.debug('Setting author cookie to %r', comment.author)
                    response.set_cookie('author', comment.author,
                                        max_age=14*24*60*60) # 2 weeks
                return redirect_to(view, snippet.id)
            else:
                form.errors[None] = 'Sorry, I think what you\'ve posted may ' \
                                    'be spam.'

        preview = form['content']

    return render(
        errors = form.errors,
        form = form,
        snippet = snippet,
        prefs = Preferences(request),
        preview = preview
    )


@output(encoding='utf-8')
def download(request, response, docid):
    snippet = Snippet.load(app.db, docid) or abort(404)
    lexer = get_lexer_for_mimetype(snippet.mimetype)
    extensions = [n.lstrip('*') for n in lexer.filenames if n.startswith('*.')]
    if extensions:
        extension = extensions[0]
    else:
        extension = '.txt'
    match(etag=snippet.rev)
    response.content_type = str(snippet.mimetype)
    response.headers['Content-Disposition'] = str(
        'attachment;filename=%s%s' % (snippet.id, extension)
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
        '#content .highlighted td'
    )


if __name__ == '__main__':
    from diva.server import main
    main(Scratchpad(
        db_uri = 'http://127.0.0.1:5984/scratchpad/',
        csrf_protection = False,
        debug = True,
        doctype = 'html5',
        locale = 'en_GB',
        timezone = 'UTC'
    ))
