# -*- coding: utf-8 -*-
#
# Copyright (C) 2007-2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

"""Convenience routines for sending email messages."""

from email.MIMEBase import MIMEBase
from email.MIMEText import MIMEText
from email.Utils import formatdate
import logging
from random import getrandbits
import smtplib
import socket
from time import time
from urlparse import urlsplit

from diva import app
from diva.util import parse_bool

__all__ = ['send_mail', 'smtp_configured']
__docformat__ = 'restructuredtext en'

log = logging.getLogger('diva.mail')


class CachedDNSName(object):

    def __str__(self):
        if not hasattr(self, '_fqdn'):
            self._fqdn = socket.getfqdn()
        return self._fqdn


DNS_NAME = CachedDNSName()


def send_mail(subject, body, recipients, sender=None, quiet=True):
    """Send an email with the specified `subject` and `body` to a set of
    recipients.

    This function relies on a number of options being set in the global
    configuration:

    ``smtp_server``
        specifies the host name of the SMTP server to use
    ``smtp_port``
        specifies the port number of the SMTP server to use
    ``smtp_username``
        the username to use for SMTP authentication
    ``smtp_password``
        the password to use for SMTP authentication
    ``smtp_tls``
        whether to use TLS for the SMTP connection

    ``email_from``
        the email address to use by default in the "From" header

    Exceptions raised by the underlying ``smtplib`` module are by default
    caught and logged, unless the `quiet` parameter is set to ``False``, which
    causes exceptions to be propagate outside this function.

    :param subject: the subject of the mail
    :param body: the body of the mail; either a string or a ``MIMEBase`` object
    :param recipients: one or more email addresses (either as a list of
                       strings, or a comma-separated string) that represent
                       the main recipients of the mail
    :param sender: the email address to use for the "From" header
    :param quiet: whether exceptions should be caught and logged, instead of
                  being propagated up.
    """
    config = app.config

    if not sender:
        sender = config.get('email_from', '').strip()
        if not sender:
            if hasattr(app.ctxt, 'request'):
                host = urlsplit(app.ctxt.request.host_url)[1]
                sender = 'noreply@%s' % host
            else:
                log.warn('No from address configured, email %r not sent',
                         subject)

    log.debug('Send email %r from %r to %r', subject, sender, recipients)
    if isinstance(recipients, (list, tuple)):
        recipients = ', '.join(recipients)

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
    message['From'] = sender
    message['To'] = recipients
    message['Date'] = formatdate()
    message['Message-ID'] = '<%d.%s@%s>' % (
        time(), str(getrandbits(64)), DNS_NAME
    )

    try:
        hostname = config.get('smtp_server')
        assert hostname, 'SMTP server name not configured'
        port = app.config.get('smtp_port')
        if port is not None:
            port = int(port)
        server = smtplib.SMTP(hostname, port)

        if parse_bool(config.get('smtp_tls')):
            server.ehlo()
            server.starttls()
            server.ehlo()

        username = config.get('smtp_username')
        password = config.get('smtp_password')
        if username and password:
            log.debug('Using SMTP server %r, authenticating as %r', hostname,
                      username)
            server.login(username, password)
        else:
            log.debug('Using SMTP server %r', hostname)

        server.sendmail(sender, recipients, message.as_string())
        server.quit()
    except Exception, e:
        if not quiet:
            raise
        log.warn('Error sending mail: %s', e, exc_info=True)


def smtp_configured():
    return 'smtp_server' in app.config
