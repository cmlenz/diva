# -*- coding: utf-8 -*-
#
# Copyright (C) 2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

"""Logging handler that sends log messages to Firefix over the Firebug and
FirePHP extensions. See <http://www.firephp.org/> for more information.
"""

from time import time
import logging
import re

from diva import app
from simplejson import dumps

__all__ = ['FirePHPHandler']
__docformat__ = 'restructuredtext en'


class FirePHPHandler(logging.Handler):

    LEVEL_MAP = {'DEBUG': 'LOG'}
    USER_AGENT_RE = re.compile(r'\sFirePHP\/([\.|\d]*)\s?')

    def emit(self, record):
        request = getattr(app.ctxt, 'request', None)
        if not request or not self.USER_AGENT_RE.search(request.user_agent):
            return
        response = app.ctxt.response

        counter = request.environ.get('diva.firephp_counter', 2)

        if counter <= 2:
            response.headers['X-FirePHP-Data-100000000001'] = '{'
            response.headers['X-FirePHP-Data-300000000001'] = '"FirePHP.Firebug.Console":['
            response.headers['X-FirePHP-Data-399999999999'] = '["__SKIP__"]],'
            response.headers['X-FirePHP-Data-999999999999'] = '"__SKIP__":"__SKIP__"}'

        prefix = '3' + str(int(time()))[-3:] + ('%08d' % counter)
        response.headers['X-FirePHP-Data-' + prefix] = dumps([
            self.LEVEL_MAP.get(record.levelname, record.levelname),
            record.getMessage()
        ]) + ','
        request.environ['diva.firephp_counter'] = counter + 1
