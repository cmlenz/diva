# -*- coding: utf-8 -*-

from datetime import datetime
import logging
from math import ceil
try:
    from xml.etree import ElementTree as et
except ImportError:
    from elementtree import ElementTree as et

from diva import app
from diva.http import abort, allow, match
from diva.routing import abs_url, path_to
from diva.templating import output, render
from genshi.core import Stream, START, END
from genshi.filters import HTMLSanitizer, Transformer
from genshi.input import HTML
from genshi.path import Path

from divan.model import Post

log = logging.getLogger('divan.publish')


@allow('GET')
@output('publish/service.xml', mimetype='application/atomsvc+xml')
def service(request, response):
    return render()


@allow('GET')
@output('publish/categories.xml', mimetype='application/atom+xml')
def categories(request, response):
    return render(
        categories = Post.all_tags()
    )


@allow('GET', 'POST')
@output('publish/collection.xml', mimetype='application/atom+xml')
def collection(request, response, collection):
    if collection == 'entries':
        if request.method in ('GET', 'HEAD'):
            page = int(request.GET.get('p', '1'))
            offset = (page - 1) * 10
            results = Post.by_update(eager=True, descending=True, count=10,
                                     skip=offset)
            return render(
                entries = list(results),
                num_pages = int(ceil(results.total_rows / 10)),
                page = page,
                per_page = 10,
                name = collection,
                is_media = False
            )

        elif request.method == 'POST':
            post = Post(slug=request.headers.get('Slug'), time=datetime.now())
            _update_post(post, request.body)
            post.store(app.db)
            log.info('Created entry %r', post.title)

            response.status_int = 201
            location = abs_url(path_to('atom_member', 'entries', post.id))
            response.headers['Location'] = str(location)
            response.headers['Content-Location'] = str(location)
            response.etag = str(post.rev)
            return render('publish/member.xml',
                collection_name = collection,
                entry = post
            )

        else:
            abort(405)

    # No collections outside the hardcoded 'entries' right now
    abort(404)


@allow('DELETE', 'GET', 'PUT')
@output('publish/member.xml', mimetype='application/atom+xml;type=entry')
def member(request, response, collection, id):
    if collection == 'entries':
        post = Post.load(app.db, id) or abort(404)
        match(etag=post.rev)

        if request.method == 'DELETE':
            del app.db[post.id]
            return []

        elif request.method in ('GET', 'HEAD'):
            return render(
                collection_name = collection,
                entry = post
            )

        elif request.method == 'PUT':
            _update_post(post, request.body)
            post.store(app.db)
            log.info('Updated entry %r', post.title)

            return render('publish/member.xml',
                collection_name = collection,
                entry = post
            )

        else:
            abort(405)

    # No collections outside the hardcoded 'entries' right now
    abort(404)


def _extract_summary(body):
    html = HTML('<div>' + body + '</div>')
    return html.select("p[1]//text()").render('text', encoding=None)


def _parse_entry(data):
    retval = {}
    entry = et.fromstring(data)

    ATOM_NS = 'http://www.w3.org/2005/Atom',
    APP_NS = 'http://purl.org/atom/app#'

    # TODO: support @type
    title = entry.find('{%s}title' % ATOM_NS)
    if title is not None:
        retval['title'] = title.text
    else:
        retval['title'] = None

    # TODO: support @type
    summary = entry.find('{%s}summary' % ATOM_NS)
    if summary is not None:
        retval['summary'] = summary.text
    else:
        retval['summary'] = None

    # TODO: support XHTML/XML type, and base64 content
    content = entry.find('{%s}content' % ATOM_NS)
    if content is not None:
        ctype = content.attrib['type']
        if ctype in ('text', 'html') or ctype.lower().startswith('text/'):
            content = content.text.strip()
        retval['content'] = content
    else:
        retval['content'] = None

    retval['categories'] = []
    for category in entry.findall('{%s}category' % ATOM_NS):
        retval['categories'].append(category.attrib['term'])

    retval['draft'] = False
    control = entry.find('{%s}control' % APP_NS)
    if control is not None:
        draft = control.find('{%s}draft' % APP_NS)
        if draft is not None and draft.text.strip() == 'yes':
            retval['draft'] = True

    return retval


def _split_body_extended(stream):
    parts = [[]]
    stream = iter(stream)
    test = Path('//hr[@id="more"]').test(ignore_context=True)

    for event in stream:
        result = test(event, {}, {})
        if result is True:
            if event[0] is START:
                depth = 1
                while depth > 0:
                    subevent = stream.next()
                    if subevent[0] is START:
                        depth += 1
                    elif subevent[0] is END:
                        depth -= 1
                    test(subevent, {}, {}, updateonly=True)
            parts.append([])
        else:
            parts[-1].append(event)

    for idx, part in enumerate(parts):
        parts[idx] = Stream(part).render('xhtml', strip_whitespace=False,
                                         encoding=None).strip()
    if len(parts) == 1:
        parts.append('')

    return tuple(parts[:2])


def _update_post(post, data):
    entry = _parse_entry(data)

    post.title = entry['title']
    post.author = app.ctxt.request.environ.get('REMOTE_USER')
    post.tags = [tag for tag in entry['categories']]

    body = HTML(entry['content']) | HTMLSanitizer() | \
           Transformer('.[local-name()="div"]').unwrap()
    post.body, post.extended = _split_body_extended(body)

    if 'summary' in entry:
        post.summary = entry['summary']
    elif not post.summary:
        post.summary = _extract_summary(post.body)
