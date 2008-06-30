# -*- coding: utf-8 -*-

from datetime import datetime
import logging
from math import ceil

from diva import app
from diva.http import abort, match
from diva.routing import abs_url, path_to
from diva.templating import output, render
import feedparser

from divan.model import Post

log = logging.getLogger('divan.publish')

@output('publish/service.xml', mimetype='application/atomsvc+xml')
def service(request, response):
    return render()

@output('publish/categories.xml', mimetype='application/atom+xml')
def categories(request, response):
    return render(
        categories = Post.all_tags()
    )

@output('publish/collection.xml', mimetype='application/atom+xml')
def collection(request, response, collection):
    if collection == 'entries':
        if request.method in ('GET', 'HEAD'):
            page = int(request.GET.get('p', '1'))
            offset = (page - 1) * 10
            results = Post.by_time(eager=True, descending=True, count=10,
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
            feed = feedparser.parse(request.body)
            post = Post(slug=request.headers.get('Slug'), time=datetime.now())
            post.update_from_entry(feed.entries[0])
            post.store(app.db)
            log.info('Created entry %r', post.title)

            response.status_int = 201
            location = abs_url(path_to.atom_member('entries', post.id))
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
            feed = feedparser.parse(request.body)
            post.update_from_entry(feed.entries[0])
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
