#!/usr/bin/env python
# -*- coding: utf-8 -*-

from cgi import parse_header
import logging
import re
from SimpleXMLRPCServer import SimpleXMLRPCDispatcher
from StringIO import StringIO
import sys
import textwrap
from urllib import unquote
from urlparse import urlsplit
from xmlrpclib import ServerProxy, Error, Fault

from BeautifulSoup import BeautifulSoup
from diva import app
from diva.http import abort
from diva.routing import abs_url, path_to
from diva.templating import output
from diva.utils import truncate
from genshi.util import striptags
from httplib2 import Http

from divan import moderation, view
from divan.model import Post, Ping

log = logging.getLogger('divan.pings')


def collect_links(html):
    """Collect any links contained in the given HTML string."""
    soup = BeautifulSoup(html)
    for link in soup.findAll('a', href=True):
        href = link.get('href')
        if href and (href.startswith('http://') or
                     href.startswith('https://')):
            yield unquote(href)
    for blockquote in soup.findAll('blockquote', cite=True):
        cite = blockquote.get('cite')
        if cite and (cite.startswith('http://') or
                     cite.startswith('https://')):
            yield unquote(cite)
    for q in soup.findAll('q', cite=True):
        cite = q.get('cite')
        if cite and (cite.startswith('http://') or
                     cite.startswith('https://')):
            yield unquote(cite)


def find_rpc_uri(html):
    """Find the pingback URL in the given HTML document."""
    soup = BeautifulSoup(html)
    link = soup.findAll('link', rel='pingback')
    if link:
        return link[0]['href']


def collect_pingbacks(html):
    """Collect all links in the given HTML snippet, and find the associated
    pingback URL by retrieving the linked document via HTTP.
    """
    http = Http()
    for dst_uri in set(collect_links(html)):
        try:
            resp, body = http.request(dst_uri, method='HEAD')
            if resp.status != 200:
                log.warn('Could not retrieve URL for pingback: %d %s',
                         resp.status, resp.reason)
                continue
            rpc_uri = resp.get('x-pingback')
            if not rpc_uri:
                mimetype = resp.get('content-type')
                if mimetype:
                    mimetype, _ = parse_header(mimetype)
                if mimetype in ('application/xhtml+xml', 'text/html'):
                    if not body:
                        resp, body = http.request(dst_uri, method='GET')
                        if resp.status != 200:
                            log.warn('Could not retrieve URL for pingback: %d %s',
                                     resp.status, resp.reason)
                            continue
                    rpc_uri = find_rpc_uri(body)
            if not rpc_uri:
                log.warn('No pingback URL found for %r', dst_uri)
                continue

            yield rpc_uri, dst_uri
        except Exception, e:
            log.warn('Could not get pingback info for %r: %s', dst_uri, e,
                     exc_info=True)


def send_pingbacks(src_uri, html):
    """Notify all pingback-enabled sites that are linked to from the given HTML
    snippet.
    """
    for rpc_uri, dst_uri in collect_pingbacks(html):
        server = ServerProxy(rpc_uri)
        try:
            log.info('Attempting to send ping %r about %r via %r', dst_uri,
                     src_uri, rpc_uri)
            server.pingback.ping(src_uri, dst_uri)
            yield dst_uri
        except Error:
            log.error('Failed to ping %r about %r via %r', dst_uri,
                      src_uri, rpc_uri, exc_info=True)


def pingback_received(request, src_uri, dst_uri):
    log.info('Received ping on %r by %r', src_uri, dst_uri)

    # Make sure that the dst_uri matches the domain we're on
    scheme, host, path = urlsplit(dst_uri)[:3]
    if scheme != request.scheme or host != request.host or \
            not path.startswith(request.script_name):
        raise Fault(32, 'The specified target URI does not exist')

    # Map the dst_uri back to a post in the database
    func, params = app.routing.match(path)
    if func is None:
        raise Fault(32, 'The specified target URI does not exist')
    if func is not view.post:
        raise Fault(33, 'The specified target URI cannot be used as a target')
    posts = list(Post.by_slug()[(params['year'], params['month'],
                                 params['slug'])])
    if not posts:
        raise Fault(32, 'The specified target URI does not exist')
    post = posts[0]
    if not post.allow_pings:
        raise Fault(33, 'The specified target URI cannot be used as a target')

    # Check whether we already have a pingback on file for that post and
    # src_uri combination
    existing = app.db.view('_view/pings/by_uri')[(post.id, src_uri)]
    if len(existing):
        raise Fault(48, 'The pingback has already been registered')

    log.info('Fetching resource at %r', src_uri)
    try:
        http = Http()
        resp, body = http.request(src_uri, method='GET')
        if resp.status != 200:
            raise Fault(16, 'The specified source URL does not exist')
    except Exception, e:
        log.exception(e)
        raise Fault(16, 'The specified source URL does not exist')

    # Parse the source resource using BeautifulSoup, and look for a link
    # to dst_uri
    log.info('Parsing HTML body of %r ...', src_uri)
    soup = BeautifulSoup(body)
    link = soup.findAll('a', href=dst_uri)
    if not link:
        raise Fault(17, 'The source URL does not contain a link to the '
                        'target URL')

    # Grab the title, author, and an excerpt from the source around the link
    meta_author = soup.find('meta', attrs={'name': re.compile('author', re.I)})
    if meta_author:
        author = meta_author['content'].strip()
    else:
        author = None
    title = soup.find('title').string.strip()
    excerpt = truncate(striptags(unicode(link[0].parent)), 240)

    # Store the pingback in the database, but mark it as needing review.
    # That is, the pingback is not immediately published.
    ping = Ping(post_id=post.id, uri=src_uri, title=title, author=author,
                excerpt=excerpt)
    ping.store(app.db)

    moderation.notify(post, ping)
    return 'Thanks'


@output(mimetype='application/xml')
def xmlrpc(request, response):
    if request.method != 'POST':
        abort(405, headers=[('Allow', 'POST')])
    if sys.version_info[:2] < (2, 5):
        dispatcher = SimpleXMLRPCDispatcher()
    else:
        dispatcher = SimpleXMLRPCDispatcher(False, 'utf-8')
    dispatcher.register_introspection_functions()

    def handle_ping(src_uri, dst_uri):
        try:
            return pingback_received(request, src_uri, dst_uri)
        except Fault:
            raise
        except Exception, e:
            log.error('Error handling pingback: %s', e, exc_info=True)
            raise Fault(0, 'Internal error')

    dispatcher.register_function(handle_ping, 'pingback.ping')
    clen = int(request.headers['content-length'])
    return dispatcher._marshaled_dispatch(request.body.read(clen))
