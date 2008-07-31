#!/usr/bin/env python
# -*- coding: utf-8 -*-

from datetime import datetime
import logging
import operator
import os
try:
    import pysqlite2.dbapi2 as sqlite3
except ImportError:
    import sqlite3

from diva import app
from diva.auth import AuthMixIn, Principal, make_ticket, require, authn_filter
from diva.core import Application
from diva.errors import error_filter
from diva.forms import Form, TextValidator, form_filter
from diva.http import abort, caching_filter
from diva.i18n import l10n_filter
from diva.routing import redirect_to
from diva.templating import output, render, template_filter
from genshi.input import HTML
from genshi.filters import HTMLSanitizer

from geddit.model import Link, Comment

log = logging.getLogger('geddit.app')


class Geddit(Application, AuthMixIn):
    package = 'geddit'

    def __init__(self, db_path=None, **kwargs):
        basedir = os.path.dirname(__file__)
        Application.__init__(self,
            locale_dir=os.path.join(basedir, 'locale'),
            **kwargs
        )
        self.config['db_path'] = db_path

    def authenticate(self, username, password=None):
        return Principal(username)

    def is_authorized(self, principal, action=None, resource=None):
        return not principal.is_anonymous

    def db(self):
        if not hasattr(self.ctxt, 'db'):
            con = sqlite3.connect(self.config['db_path'])
            con.isolation_level = None
            con.row_factory = sqlite3.Row
            self.ctxt.db = con
        return self.ctxt.db
    db = property(db)

    def get_filters(self, environ):
        return [
            error_filter,       # Catch exceptions and display error page
            template_filter,    # Serialize template output
            l10n_filter,        # Perform localization
            authn_filter,       # Perform authentication
            caching_filter,     # Apply cache-control headers
            form_filter,        # Automatic CSRF protection
        ]


@output('index.html')
def index(request, response):
    return render(links=Link.all())


class LinkForm(Form):
    username = TextValidator(required=True)
    url = TextValidator(required=True)
    title = TextValidator(required=True)


@output('submit.html')
def submit(request, response):
    require(action='submit_link')
    form = LinkForm()
    if request.method == 'POST':
        if 'cancel' in request.POST:
            redirect_to(index)
        if form.validate(request.POST):
            link = Link(**form.data)
            link.insert()
            log.info('%r submitted link to %r', link.username, link.url)
            redirect_to(info, link.id)
    return render(errors=form.errors)


@output('info.html')
def info(request, response, id):
    return render(link=Link.get(id) or abort(404))


class CommentForm(Form):
    username = TextValidator(required=True)
    content = TextValidator(required=True)


@output('comment.html')
def comment(request, response, id):
    link = Link.get(id) or abort(404)
    comment = None
    form = CommentForm()
    if request.method == 'POST':
        if 'cancel' in request.POST:
            redirect_to(info, link.id)
        if form.validate(request.POST):
            markup = HTML(form['content']) | HTMLSanitizer()
            form['content'] = markup.render('xhtml')
            comment = Comment(link_id=link.id, **form.data)
            comment.insert()
            log.info('%r submitted comment on %r', comment.username, link.url)
            if not request.is_xhr:
                redirect_to(info, link.id)
            return render('_comment.html', comment=comment,
                          num=len(link.comments) + 1)

    return render(link=link, comment=comment, errors=form.errors)


@output('index.xml', method='xml')
def feed(request, response, id=None):
    if id:
        link = Link.get(id) or abort(404)
        return render('info.xml', link=link)
    else:
        return render(links=list(Link.all()))


if __name__ == '__main__':
    from diva.server import main
    basedir = os.path.dirname(__file__)
    main(Geddit.configure(os.path.join(basedir, 'conf', 'app.cfg')))
