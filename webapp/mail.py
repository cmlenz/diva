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

"""Convenience routines for sending email messages."""

from email.MIMEBase import MIMEBase
from email.MIMEText import MIMEText
from email.Utils import formatdate
import logging
from random import getrandbits
import smtplib
import socket
from time import time

from webapp import app

__all__ = ['get_host_prefix', 'send_mail', 'smtp_available']
__docformat__ = 'restructuredtext en'

log = logging.getLogger('webapp.mail')


# Cache the hostname, but do it lazily: socket.getfqdn() can take a couple of
# seconds, which slows down the restart of the server.
class CachedDnsName(object):

    def __str__(self):
        if not hasattr(self, '_fqdn'):
            self._fqdn = socket.getfqdn()
        return self._fqdn


DNS_NAME = CachedDnsName()

def get_host_prefix():
    request = app.ctxt.request
    host = request.headers.get('Host') or request.environ.get('SERVER_NAME')
    return '[%s] ' % host

def send_mail(subject, body, from_address, to_addresses=None):
    """Send an email with the specified `subject` and `body` to a set of
    recipients.
    
    This function relies on a number of options being set in the global
    configuration:
    
    ``smtp_server``
        specifies the host name of the SMTP server to use
    ``smtp_username``
        the username to use for SMTP authentication
    ``smtp_password``
        the password to use for SMTP authentication
    
    Exceptions raised by the underlying ``smtplib`` module are passed up as-is.
    
    :param subject: the subject of the mail
    :param body: the body of the mail; either a string or a MIME envelope
    :param from_address: the email address to use for the sender
    :param to_addresses: one or more email addresses (either as a list of
                         strings, or a comma-separated string) that represent
                         the main recipients of the mail
    """
    if not to_addresses:
        to_addresses = [a.strip() for a in
                        app.config.get('email_to', '').split(',')]

    log.debug('Send email %r from %r to %r', subject, from_address,
              to_addresses)
    if isinstance(to_addresses, (list, tuple)):
        to_addresses = ', '.join(to_addresses)

    if isinstance(body, basestring):
        if not isinstance(body, unicode):
            body = body.decode('ascii', 'replace')
        message = MIMEText(body.encode('ascii', 'replace'))
        message.set_type('text/plain')
        message.set_param('charset', 'ASCII')
    else:
        assert isinstance(body, MIMEBase)
        message = body

    message['Subject'] = subject
    message['From'] = from_address
    message['To'] = to_addresses
    message['Date'] = formatdate()
    message['Message-ID'] = '<%d.%s@%s>' % (time(), str(getrandbits(64)), DNS_NAME)

    hostname = app.config.get('smtp_server')
    assert hostname, 'SMTP server name not configured'
    server = smtplib.SMTP(hostname)

    username = app.config.get('smtp_username')
    password = app.config.get('smtp_password')
    if username and password:
        server.login(username, password)

    server.sendmail(from_address, to_addresses, message.as_string())
    server.quit()

def smtp_available():
    return 'smtp_server' in app.config
