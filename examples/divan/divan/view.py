# -*- coding: utf-8 -*-

from __future__ import division

from datetime import datetime, timedelta
from itertools import groupby
from math import ceil
from operator import attrgetter

from diva import app
from diva.http import abort, allow, caching
from diva.routing import redirect_to
from diva.templating import output, render

from divan.model import Post, Ping, Comment
from divan.utils import gravatar_hash


@allow('GET')
@caching(max_age=int(app.config.get('cache_max_age', '60')), public=True)
@output('index.html')
def index(request, response):
    return render(
        posts = list(Post.by_time(app.db, descending=True, limit=10))
    )


@allow('GET')
@caching(max_age=int(app.config.get('cache_max_age', '60')), public=True)
@output('index.xml', mimetype='application/atom+xml')
def feed(request, response):
    page = int(request.GET.get('p', '1'))
    offset = (page - 1) * 10
    results = Post.by_time(app.db, descending=True, limit=10, skip=offset)
    return render(
        posts = list(results),
        num_pages = int(ceil(results.total_rows / 10)),
        page = page,
        per_page = 10,
    )


@allow('GET')
@caching(max_age=int(app.config.get('cache_max_age', '60')), public=True)
@output('post.html')
def post(request, response, year, month, slug):
    posts = list(Post.by_slug(app.db)[(year, month, slug)]) or abort(404)
    post = posts[0]

    prev = list(Post.by_time(app.db, limit=1, startkey_docid=post.id, skip=1,
                             descending=True)
                [[post.published.isoformat() + 'Z']:])
    next = list(Post.by_time(app.db, limit=1, startkey_docid=post.id, skip=1)
                [[post.published.isoformat() + 'Z']:])

    return render(
        gravatar_hash = gravatar_hash,
        post = post,
        prev = prev and prev[0] or None,
        next = next and next[0] or None
    )


@allow('GET')
@output('post.html')
def draft(request, response, uuid):
    obj = Post.load(app.db, uuid) or abort(404)
    if not obj.draft:
        redirect_to(post, *obj.path())
    return render(
        gravatar_hash = gravatar_hash,
        post = obj,
        prev = None,
        next = None
    )


@allow('GET')
@caching(max_age=int(app.config.get('cache_max_age', '60')), public=True)
@output('archives.html')
def archives(request, response):
    if 'tag' in request.POST:
        redirect_to(tag, request.POST['tag'])
    return render(
        months = list(Post.all_months(app.db)),
        tags = list(Post.all_tags(app.db))
    )


@allow('GET')
@caching(max_age=int(app.config.get('cache_max_age', '60')), public=True)
@output('tag.html')
def tag(request, response, tag):
    return render(
        tag = tag,
        tags = Post.all_tags(app.db),
        posts = list(Post.by_tag(app.db)[[tag]:[tag, "9999"]]),
    )


@allow('GET')
@caching(max_age=int(app.config.get('cache_max_age', '60')), public=True)
@output('tag.xml', mimetype='application/atom+xml')
def tag_feed(request, response, tag):
    page = int(request.GET.get('p', '1'))
    offset = (page - 1) * 10
    results = Post.by_tag(app.db, descending=True, limit=10, skip=offset) \
                         [[tag, "9999"]:[tag]]
    return render(
        tag = tag,
        posts = list(results),
        num_pages = int(ceil(results.total_rows / 10)),
        page = page,
        per_page = 10,
    )


@allow('GET')
@caching(max_age=int(app.config.get('cache_max_age', '60')), public=True)
@output('month.html')
def month(request, response, year, month):
    posts = []
    prev = next = None
    for year_month, lst in groupby(Post.by_month(app.db),
                                   lambda x: (x.published.year,
                                              x.published.month)):
        if year_month == (year, month):
            posts = list(lst)
        elif not posts:
            prev = year_month
        else:
            next = year_month
            break
    return render(
        posts = posts,
        month = datetime(year, month, 1),
        prev = prev and datetime(prev[0], prev[1], 1) or None,
        next = next and datetime(next[0], next[1], 1) or None
    )


@allow('GET')
@output('sitemap.xml', mimetype='application/xml')
def sitemap(request, response):
    return render(
        posts = list(Post.by_time(app.db, descending=True)),
        months = Post.all_months(app.db),
        tags = Post.all_tags(app.db)
    )
