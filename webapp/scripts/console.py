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

import atexit
import code
import os

from webapp import app, config
from webapp.database import db, Version
from webapp.scripts import AbstractWebappCommand
from webapp.security import User, Role, Permission
from webapp.session import Session

__all__ = []
__docformat__ = 'restructuredtext en'


class ConsoleCommand(AbstractWebappCommand):

    summary = 'Run interactive console'

    def execute(self):
        scope = {
            'app': app._current_obj(),
            'config': config._current_obj(),
            'db': db._current_obj(),
            'User': User, 'Role': Role, 'Permission': Permission,
            'Session': Session, 'Version': Version
        }

        self._setup_readline(scope)
        code.interact('Welcome to Webapp', local=scope)

    def _setup_readline(self, scope):
        # Provide readline with history and completion support if available
        try:
            import readline
        except ImportError:
            return

        try:
            from rlcompleter import Completer
            readline.set_completer(Completer(scope).complete)
            readline.parse_and_bind('tab: complete')
        except ImportError:
            pass

        history_path = os.path.expanduser('~/.webapp_history')
        try:
            if not os.path.exists(history_path):
                # create an empty history file
                fileobj = open(history_path, 'w')
                fileobj.close()
            readline.read_history_file(history_path)
            atexit.register(readline.write_history_file, history_path)
        except IOError:
            # Sorry, no history for you
            pass
