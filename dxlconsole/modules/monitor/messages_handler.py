from __future__ import absolute_import
import logging

import tornado
import tornado.escape
from bs4 import BeautifulSoup
from dxlbootstrap.util import MessageUtils
from dxlclient import Message, json

import dxlconsole.util
from dxlconsole.handlers import BaseRequestHandler

logger = logging.getLogger(__name__)


class MessagesHandler(BaseRequestHandler):
    """
    Handles fetch requests for pending messages.
    """

    # The max size to send down for the details payload
    _MAX_DETAILS_PAYLOAD_LENGTH = 10000

    # The max size to send down for the table payload
    _MAX_TABLE_PAYLOAD_LENGTH = 500

    def __init__(self, application, request, module):
        """
        Constructor parameters:

        :param application: The application associated with the request handler
        :param request: The request
        :param module: The module this request handler is associated with
        """
        super(MessagesHandler, self).__init__(application, request)
        self._module = module

    def data_received(self, chunk):
        """
        Invoked when streamed request data is received

        :param: chunk The next chuck of data
        """
        pass

    @staticmethod
    def escape(html):
        """Returns the given HTML with ampersands, quotes and carets encoded."""
        return html \
            .replace('&', '&amp;') \
            .replace('<', '&lt;') \
            .replace('>', '&gt;') \
            .replace('"', '&quot;') \
            .replace("'", '&#39;')

    @tornado.web.authenticated
    def get(self, *args, **kwargs):
        """HTTP GET"""
        client_id = self.get_query_argument("clientId", "null")
        if client_id == "null":
            self.write(dxlconsole.util.create_sc_error_response(
                "No client ID sent with request."))
            return

        response_wrapper = dxlconsole.util.create_sc_response_wrapper()

        response = response_wrapper["response"]

        messages = self._module.drain_messages(client_id)

        if messages:
            for message in messages:
                # If we have a topic stored as a response for this message ID
                # use it instead of the response topic
                topic = self._module.get_message_topic(message)
                if message.message_type == Message.MESSAGE_TYPE_ERROR:
                    payload = self.escape((message.error_message or "") + " (" + str(
                        message.error_code) + ")")
                    original_payload = payload
                else:
                    decoded_payload = MessageUtils.decode_payload(message)
                    if len(decoded_payload) > self._MAX_TABLE_PAYLOAD_LENGTH:
                        original_payload = tornado.escape.xhtml_escape(
                            decoded_payload[0:self._MAX_TABLE_PAYLOAD_LENGTH]) + " ..."
                    else:
                        original_payload = tornado.escape.xhtml_escape(decoded_payload)
                    try:
                        payload = "<pre><code>" + \
                                  self.escape(
                                      MessageUtils.dict_to_json(
                                          MessageUtils.json_payload_to_dict(
                                              message), True)) \
                                  + "</code></pre>"
                    except Exception:
                        try:
                            xml_payload = BeautifulSoup(decoded_payload,
                                                        "html.parser")
                            payload = "<pre lang='xml'><code>" + self.escape(
                                xml_payload.prettify()) + "</code></pre>"
                        except Exception as ex:
                            logger.exception(ex)
                            payload = tornado.escape.xhtml_escape(decoded_payload)
                    if len(payload) > self._MAX_DETAILS_PAYLOAD_LENGTH:
                        payload = payload[0:self._MAX_DETAILS_PAYLOAD_LENGTH] + \
                                  " ..."

                message_type = "Event" if message.message_type == Message.MESSAGE_TYPE_EVENT \
                    else "Response" if message.message_type == Message.MESSAGE_TYPE_RESPONSE \
                    else "Request" if message.message_type == Message.MESSAGE_TYPE_REQUEST \
                    else "Error Response" if message.message_type == Message.MESSAGE_TYPE_ERROR \
                    else "Unknown"

                message_entry = {
                    'topic': tornado.escape.xhtml_escape(topic or ""),
                    'received': '',
                    'id': tornado.escape.xhtml_escape(message.message_id or ""),
                    'type': message_type,
                    'payload': payload,
                    'originalPayload': original_payload,
                    'sourceBroker': tornado.escape.xhtml_escape(message.source_broker_id or ""),
                    'sourceClient': tornado.escape.xhtml_escape(message.source_client_id or ""),
                    'otherFields': "<pre><code>" +
                                   self.escape(MessageUtils.dict_to_json(
                                       message.other_fields, True)) +
                                   "</code></pre>"
                }
                response["data"].append(message_entry)

        logger.debug(
            "Message handler response: %s", json.dumps(response_wrapper))
        self.write(response_wrapper)
