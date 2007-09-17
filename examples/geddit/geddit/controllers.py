from datetime import datetime
import operator

from couchdb import Server
from genshi.input import HTML
from genshi.filters import HTMLSanitizer
from webapp import app
from webapp.http import abort
from webapp.routing import redirect_to
from webapp.templating import output, render

from geddit.forms import LinkForm, CommentForm

@output('index.html')
def index(request, response):
    db = app.couchdb
    docs = []
    for doc_id in db:
        docs.append(db[doc_id])
    links = sorted(docs, key=operator.itemgetter('time'))
    return render(links=links)

@output('submit.html')
def submit(request, response):
    form = LinkForm()
    if request.method == 'POST':
        if 'cancel' in request.POST:
            redirect_to(index)
        if form.validate(request.POST):
            form['time'] = datetime.utcnow().isoformat()
            doc_id = app.couchdb.create(**form.data)
            redirect_to(info, doc_id)
    return render(errors=form.errors)

@output('info.html')
def info(request, response, id):
    return render(link=app.couchdb.get(id) or abort(404))

@output('comment.html')
def comment(request, response, id):
    db = app.couchdb
    link = db.get(id) or abort(404)
    form = CommentForm()
    if request.method == 'POST':
        if 'cancel' in request.POST:
            redirect_to(info, link.id)
        if form.validate(request.POST):
            markup = HTML(form['content']) | HTMLSanitizer()
            form['content'] = markup.render('xhtml')
            form['time'] = datetime.utcnow().isoformat()
            link.setdefault('comments', []).append(form.data)
            db[link.id] = link
            if not request.is_xhr:
                redirect_to(info, link.id)
            return render('_comment.html', comment=link['comments'][-1],
                          num=len(link['comments']))

    if request.is_xhr:
        return render('_form.html', link=link, errors=form.errors)
    else:
        return render(link=link, comment=None, errors=form.errors)

@output('index.xml', method='xml')
def feed(request, response, id=None):
    db = app.couchdb
    if id:
        link = db.get(id) or abort(404)
        return render('info.xml', link=link)
    else:
        docs = []
        for doc_id in db:
            docs.append(db[doc_id])
        links = sorted(self.data.values(), key=operator.attrgetter('time'))
        return render(links=links)
