# -*- coding: utf-8 -*-
#
# Copyright (C) 2007 Edgewall Software
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution. The terms
# are also available at http://webapp.edgewall.org/wiki/License.
#
# This software consists of voluntary contributions made by many
# individuals. For the exact contribution history, see the revision
# history and logs, available at http://webapp.edgewall.org/log/.

from datetime import datetime, timedelta

from webapp.database import db
from webapp.scripts import AbstractWebappCommand
from webapp.session import purge, Session

__all__ = []
__docformat__ = 'restructuredtext en'


class PurgeSessionsCommand(AbstractWebappCommand):

    summary = 'Purge expired sessions from database'
    usage = 'CONFIG_FILE <minutes>'
    max_args = 2

    def execute(self, minutes=60):
        delta = timedelta(minutes=int(minutes))
        print 'Purging all sessions not updated since %s' % (
            datetime.now() - delta
        )

        if self.ask('Are you sure you want to do that?'):
            print '%d session(s) deleted' % purge(delta)
