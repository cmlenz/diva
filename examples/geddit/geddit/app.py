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
from diva.auth import AuthMixIn, Principal, require, check_password, \
                      encrypt_password, generate_password
from diva.core import Application
from diva.forms import Form, TextValidator
from diva.http import abort
from diva.i18n import _
from diva.mail import send_mail
from diva.routing import redirect_to
from diva.templating import output, render
from genshi.input import HTML
from genshi.filters import HTMLSanitizer

from geddit.model import Link, Comment, User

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
        user = User.get(username)
        if user and (password is None or
                     check_password(password, user.password)):
            return Principal(user.name)

    def is_authorized(self, principal, action=None, resource=None):
        if action in ('create_user', 'delete_user'):
            return principal.is_admin
        elif action in ('delete_comment',):
            return principal.is_moderator
        return not principal.is_anonymous

    def db(self):
        if not hasattr(self.ctxt, 'db'):
            db_path = self.config['db_path']
            log.debug('Using SQLite database at %s', os.path.abspath(db_path))
            con = sqlite3.connect(db_path)
            con.isolation_level = None
            con.row_factory = sqlite3.Row
            self.ctxt.db = con
        return self.ctxt.db
    db = property(db)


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


class RegistrationForm(Form):
    username = TextValidator(required=True, min_length=4)
    email = TextValidator(required=True)


@output('register.html')
def register(request, response):
    form = RegistrationForm()
    if request.method == 'POST':
        back = request.POST.get('back', request.application_url)
        if form.validate(request.POST):
            password = generate_password()
            user = User(form['username'], encrypt_password(password),
                        form['email'])
            user.insert()
            send_mail(
                subject = _('Your registration at Geddit'),
                body = 'Your password is %s' % password,
                from_address = 'noreply@cmlenz.net',
                to_addresses = [user.email]
            )
            redirect_to(back)
    else:
        back = request.GET.get('back', request.referer)
    return render(errors=form.errors, back=back)


if __name__ == '__main__':
    from diva.server import main
    basedir = os.path.dirname(__file__)
    main(Geddit.configure(os.path.join(basedir, 'conf', 'app.cfg')))
