# -*- coding: utf-8 -*-

from datetime import datetime, timedelta
import logging

from diva import app
from diva.http import allow, caching, match
from diva.templating import output, render

from divan.model import PageView

log = logging.getLogger('divan.tracking')


GIF = 'GIF89a\x01\x00\x01\x00\x00\xff\x00,\x00\x00\x00\x00\x01\x00\x01\x00' \
      '\x00\x02\x00;'
HASH = hex(hash(GIF))[2:]


@allow('GET')
@caching(must_revalidate=True)
@output(mimetype='image/gif')
def beacon(request, response):
    pageview = PageView(
        time=datetime.utcnow(),
        url = request.GET.get('url'),
        title = request.GET.get('title'),
        referrer = request.GET.get('referrer'),
        language = request.GET.get('language'),
        addr = request.remote_addr,
        user_agent = request.user_agent
    )

    screen = request.GET.get('screen')
    if screen:
        try:
            screen_width, screen_height = (int(x) for x in screen.split('x'))
            pageview.screen = {
                'width': screen_width,
                'height': screen_height
            }
        except (ValueError, TypeError):
            log.warn('Could not parse screen dimensions from %r', screen)

    window = request.GET.get('window')
    if window:
        try:
            window_width, window_height = (int(x) for x in window.split('x'))
            pageview.window = {
                'width': window_width,
                'height': window_height
            }
        except (ValueError, TypeError):
            log.warn('Could not parse window dimensions from %r', window)

    depth = request.GET.get('depth')
    if depth:
        try:
            pageview.depth = int(depth)
        except ValueError:
            log.warn('Could not parse color depth from %r', depth)

    cookies = request.GET.get('cookies')
    if depth:
        pageview.cookies = cookies == 'true'

    tzoffset = request.GET.get('tzoffset')
    if tzoffset:
        try:
            pageview.tzoffset = int(tzoffset)
        except ValueError:
            log.warn('Could not parse timezone offset from %r', tzoffset)

    pageview.store(app.db)

    match(etag=HASH)
    return GIF


@allow('GET')
@output('statistics.html')
def statistics(request, response):
    startdate = datetime.utcnow() - timedelta(days=30)
    pageviews = PageView.by_time(app.db, endkey=[startdate.isoformat()], descending=True)
    return render(pageviews=pageviews)
