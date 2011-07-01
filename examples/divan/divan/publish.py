# -*- coding: utf-8 -*-

from datetime import datetime
import logging
from math import ceil
import os
import re
import shutil
import unicodedata
try:
    from xml.etree import ElementTree as et
except ImportError:
    from elementtree import ElementTree as et

from babel.util import UTC
from diva import app, static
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
    return render(
        have_media = app.config.get('media_dir') is not None
    )


@allow('GET')
@output('publish/categories.xml', mimetype='application/atom+xml')
def categories(request, response):
    return render(
        categories = Post.all_tags(app.db)
    )


@allow('GET', 'POST')
@output('publish/collection.xml', mimetype='application/atom+xml')
def collection(request, response, collection):
    media_dir = app.config.get('media_dir')
    if collection not in ('entries', 'media'):
        # No collections outside the hardcoded 'entries' and 'media' right now
        abort(404)
    if not media_dir and collection == 'media':
        # No media dir configured
        abort(404)

    if request.method == 'POST':
        slug = request.headers.get('Slug')
        entry = None

        if collection == 'entries':
            entry = Post(time=datetime.now())
            _update_post(entry, request.body)
            entry.slug = _make_slug(slug and slug or entry.title)
            entry.store(app.db)
            log.info('Created entry %r', entry.title)
            location = abs_url(path_to('atom_member', 'entries', entry.id))
            response.etag = str(entry.rev)

        else:
            stem, ext = os.path.splitext(slug)
            filename = _make_slug(stem) + ext.lower()
            filepath = os.path.normpath(os.path.join(media_dir, filename))
            log.info('Storing media resource to %r', filepath)
            fileobj = open(filepath, 'wb')
            try:
                fileobj.write(request.body_file.read(request.content_length))
            finally:
                fileobj.close()
            entry = _wrap_media_entry(filepath)
            location = abs_url(path_to('atom_member', 'media', filename))

        response.status_int = 201
        response.headers['Location'] = str(location)
        response.headers['Content-Location'] = str(location)
        return render('publish/member.xml',
            collection_name = collection,
            entry = entry,
            is_media = collection == 'media'
        )

    page = int(request.GET.get('p', '1'))
    offset = (page - 1) * 10

    if collection == 'entries':
        entries = Post.view(app.db, 'posts/by_update', include_docs=True,
                            descending=True, limit=10, skip=offset)
        num_entries = entries.total_rows
    else:
        filenames = os.listdir(media_dir)
        entries = [_wrap_media_entry(os.path.join(media_dir, filename))
                   for filename in filenames[offset:offset + 10]]
        num_entries = len(filenames)

    return render(
        entries = list(entries),
        num_pages = int(ceil(num_entries / 10)),
        page = page,
        per_page = 10,
        name = collection,
        is_media = collection == 'media'
    )


@allow('DELETE', 'GET', 'PUT')
@output('publish/member.xml', mimetype='application/atom+xml;type=entry')
def member(request, response, collection, id):
    media_dir = app.config.get('media_dir')
    if collection not in ('entries', 'media'):
        # No collections outside the hardcoded 'entries' and 'media' right now
        abort(404)
    if not media_dir and collection == 'media':
        # No media dir configured
        abort(404)

    if collection == 'entries':
        post = Post.load(app.db, id) or abort(404)
        match(etag=post.rev)

        if request.method == 'DELETE':
            del app.db[post.id]
            return []

        elif request.method == 'PUT':
            _update_post(post, request.body)
            post.store(app.db)
            log.info('Updated entry %r', post.title)

            return render('publish/member.xml',
                collection_name = collection,
                entry = post,
                is_media = False
            )

        return render(
            collection_name = collection,
            entry = post,
            is_media = False
        )

    else:
        
        filepath = os.path.join(media_dir, id)
        if not os.path.isfile(filepath):
            abort(404)

        if request.method == 'DELETE':
            os.remove(filepath)
            return []

        elif request.method == 'PUT':
            # FIXME: media metadata update... as we currently don't store meta
            #        (beyond the file name), the only thing we might be able
            #        to do here is renaming
            return render('publish/member.xml',
                collection_name = collection,
                entry = post,
                is_media = True
            )

        else:
            return render(
                collection_name = collection,
                entry = _wrap_media_entry(filepath),
                is_media = True
            )


@allow('GET', 'PUT')
def media(request, response, collection, id):
    media_dir = app.config.get('media_dir')
    if not media_dir or collection != 'media':
        # No media collections outside the hardcoded 'media' right now, or no
        # media dir configured
        abort(404)

    filepath = os.path.join(media_dir, id)

    if request.method == 'PUT':
        log.info('Updating media resource at %r', filepath)
        fileobj = open(filepath, 'wb')
        try:
            fileobj.write(request.body_file.read(request.content_length))
        finally:
            fileobj.close()
        return []

    return static.file(request, response, filepath)


def _extract_summary(body):
    html = HTML('<div>' + body + '</div>')
    return html.select("p[1]//text()").render('text', encoding=None)


def _make_slug(string, sep=u'-'):
    if not isinstance(string, unicode):
        try:
            string = string.decode('utf-8')
        except UnicodeDecodeError:
            string = string.decode('iso-8859-15')
    slug = unicodedata.normalize('NFKD', string).encode('ascii', 'ignore')
    slug = re.sub('[^\w\s-]', '', slug).strip().lower()
    return re.sub('[-\s]+', sep, slug)


def _parse_entry(data):
    retval = {}
    entry = et.fromstring(data)

    ATOM_NS = 'http://www.w3.org/2005/Atom',
    APP_NS = 'http://www.w3.org/2007/app'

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
    post.draft = entry['draft']

    if 'summary' in entry:
        post.summary = entry['summary']
    elif not post.summary:
        post.summary = _extract_summary(post.body)


def _wrap_media_entry(filepath):
    filename = os.path.basename(filepath)
    pubdate = datetime.fromtimestamp(os.path.getctime(filepath)) \
                      .replace(tzinfo=UTC)
    content_type, _ = app.mime_types.guess_type(filepath)

    def _atom_id():
        host = app.ctxt.request.host
        if ':' in host:
            host = host.split(':', 1)[0]
        return 'tag:%s,%04d-%02d-%02d:%s' % (
            host, pubdate.year, pubdate.month, pubdate.day, filename
        )

    return {
        'id': filename,
        'filename': filename,
        'title': filename,
        'summary': filename,
        'published': pubdate,
        'updated': pubdate,
        'content_type': content_type,
        'tags': [],
        'atom_id': _atom_id
    }
