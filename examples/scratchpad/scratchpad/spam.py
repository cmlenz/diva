# -*- coding: utf-8 -*-

from email.Utils import parseaddr
import logging
from urllib import urlencode
import urllib2

from diva import app

log = logging.getLogger('scratchpad.spam')


def is_spam(request, author, *content):
    akismet_key = app.config.get('akismet_key')
    if not akismet_key:
        log.warning('Akismet API key not configured')
        return

    if not verify_akismet_key(request):
        log.warning('Akismet API key verification failed!')
        return

    # Split up author into name and email, if possible
    author = author.encode('utf-8')
    author_name, author_email = parseaddr(author)
    if not author_name and not author_email:
        author_name = author

    params = {'blog': request.application_url, 'user_ip': request.remote_addr,
              'user_agent': request.user_agent,
              'referrer': request.referrer or '',
              'comment_author': author_name,
              'comment_content': u'\n'.join(content).encode('utf-8')}
    if author_email:
        params['comment_author_email'] = author_email

    akismet_url = app.config.get('akismet_url', 'rest.akismet.com/1.1/')
    check_url = 'http://%s.%scomment-check' % (
        app.config['akismet_key'],
        akismet_url
    )
    log.info('Asking %s whether content may be spam', check_url)
    req = urllib2.Request(check_url, urlencode(params))
    resp = urllib2.urlopen(req)
    if resp.read().strip().lower() != 'false':
        log.warning('Akismet says content is spam')
        return True
    log.info('Akismet says content is okay')


def verify_akismet_key(request):
    akismet_url = app.config.get('akismet_url', 'rest.akismet.com/1.1/')
    req = urllib2.Request('http://%sverify-key' % akismet_url, urlencode({
        'blog': request.application_url,
        'key': app.config['akismet_key']
    }))
    resp = urllib2.urlopen(req).read()
    return resp.strip().lower() == 'valid'
