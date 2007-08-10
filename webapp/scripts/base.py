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

import os

from paste.deploy import loadapp
from paste.script import command

__all__ = []
__docformat__ = 'restructuredtext en'


class AbstractWebappCommand(command.Command):

    usage = 'CONFIG_FILE'
    min_args = 1
    max_args = 1

    group_name = 'Webapp management'
    takes_config_file = True

    parser = command.Command.standard_parser(verbose=True)

    def command(self):
        config_file = self.args[0]
        config_dir = os.path.dirname(os.path.abspath(config_file))
        config_name = 'config:%s' % config_file

        wsgiapp = loadapp(config_name, 'dynamic', relative_to=config_dir)

        environ = {}
        wsgiapp._prepare(environ)

        try:
            self.execute(*self.args[1:])
        finally:
            wsgiapp._cleanup(environ)
