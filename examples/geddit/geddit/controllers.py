# -*- coding: utf-8 -*-

from datetime import datetime
import operator

from diva import app
from diva.http import abort
from diva.routing import redirect_to
from diva.templating import output, render
from genshi.input import HTML
from genshi.filters import HTMLSanitizer

from geddit.forms import LinkForm, CommentForm
from geddit.models import Link


@output('index.html')
def index(request, response):
    links = []
    for doc_id in app.db:
        links.append(Link.load(app.db, doc_id))
    links = sorted(links, key=operator.attrgetter('time'))
    return render(links=links)


@output('submit.html')
def submit(request, response):
    form = LinkForm()
    if request.method == 'POST':
        if 'cancel' in request.POST:
            redirect_to(index)
        if form.validate(request.POST):
            link = Link(time=datetime.now(), **form.data)
            link.store(app.db)
            redirect_to(info, link.id)
    return render(errors=form.errors)


@output('info.html')
def info(request, response, id):
    return render(link=Link.load(app.db, id) or abort(404))

@output('comment.html')
def comment(request, response, id):
    link = Link.load(app.db, id) or abort(404)
    form = CommentForm()
    if request.method == 'POST':
        if 'cancel' in request.POST:
            redirect_to(info, link.id)
        if form.validate(request.POST):
            markup = HTML(form['content']) | HTMLSanitizer()
            form['content'] = markup.render('xhtml')
            link.comments.append(time=datetime.now(), **form.data)
            link.store(app.db)
            if not request.is_xhr:
                redirect_to(info, link.id)
            return render('_comment.html', comment=link.comments[-1],
                          num=len(link.comments))

    if request.is_xhr:
        return render('_form.html', link=link, errors=form.errors)
    else:
        return render(link=link, comment=None, errors=form.errors)

@output('index.xml', method='xml')
def feed(request, response, id=None):
    if id:
        link = Link.load(app.db, id) or abort(404)
        return render('info.xml', link=link)
    else:
        links = []
        for doc_id in app.db:
            links.append(Link.load(app.db, doc_id))
        links = sorted(self.data.values(), key=operator.attrgetter('time'))
        return render(links=links)
