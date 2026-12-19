from __future__ import absolute_import
import json

import logging
import tornado
import tornado.escape
import dxlconsole.util

from dxlconsole.handlers import BaseRequestHandler

logger = logging.getLogger(__name__)


class ServiceUpdateHandler(BaseRequestHandler):
    """
    Handles requests for updates to the service listing
    """

    def __init__(self, application, request, module):
        super(ServiceUpdateHandler, self).__init__(application, request)
        self._module = module

    def data_received(self, chunk):
        pass

    @tornado.web.authenticated
    def get(self, *args, **kwargs):

        # We're only ever one level deep so if a parent is specified return an empty response
        if self.get_query_argument("parentId", "null") != "null":
            self.write(dxlconsole.util.NO_RESULT_JSON)
            return

        response_wrapper = dxlconsole.util.create_sc_response_wrapper()

        response = response_wrapper["response"]

        for service_guid in self._module.services:
            service = self._module.services[service_guid]
            logger.debug("Adding service, serviceGuid: %s", service_guid)
            entry = {"itemId": service.get("serviceGuid"),
                     "itemName": service.get("serviceType"),
                     "serviceType": service.get("serviceType"),
                     "managed": str(service.get("managed")),
                     "registrationTime": service.get("registrationTime"),
                     "ttlMins": service.get("ttlMins"),
                     "unauthorizedChannels": service.get("unauthorizedChannels"),
                     "unauthorizedTopics": list(service.get("unauthorizedChannels") or []),
                     "clientGuid": service.get("clientGuid"),
                     "certificates": service.get("certificates"),
                     "requestChannels": service.get("requestChannels"),
                     "requestTopics": list(service.get("requestChannels") or []),
                     "brokerGuid": service.get("brokerGuid"),
                     "local": service.get("local"),
                     "metaData": "<pre><code>" +
                                 tornado.escape.xhtml_escape(
                                     json.dumps(service.get("metaData"), indent=4, sort_keys=True))
                                 + "</code></pre>"}
            response["data"].append(entry)

            response['totalRows'] += 1

            for request_topic in service.get("requestChannels") or []:
                entry = {"itemId": service["serviceGuid"] + request_topic,
                         "itemName": request_topic,
                         "parentId": service["serviceGuid"]}
                response["data"].append(entry)

                response['totalRows'] += 1

        response["endRow"] = max(0, response['totalRows'] - 1)
        logger.debug("Service update handler response: %s", json.dumps(response_wrapper))
        self.write(json.dumps(response_wrapper))
