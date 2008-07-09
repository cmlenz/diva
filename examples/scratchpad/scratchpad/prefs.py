# -*- coding: utf-8 -*-


class Preferences(object):

    def __init__(self, request):
        self.request = request

    @property
    def style(self):
        return self.request.cookies.get('style', 'colorful')

    @property
    def tab_width(self):
        cookie = self.request.cookies.get('tab-width', '8')
        try:
            return int(cookie)
        except ValueError:
            return 8

    @property
    def author(self):
        return self.request.cookies.get('author', 'anonymous')

    @property
    def mimetype(self):
        return self.request.cookies.get('mimetype', 'text/plain')
