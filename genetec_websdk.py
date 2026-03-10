import base64
import configparser
import json
import requests
import ssl
from typing import Optional, Dict, Any
from urllib.parse import quote
import urllib3
from requests.adapters import HTTPAdapter

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class WebSDKService:
    """Singleton service class for Genetec WebSDK API interactions."""

    _instance: Optional["WebSDKService"] = None

    def __init__(self):
        if WebSDKService._instance is not None:
            raise Exception("This class is a singleton! Use getInstance() method.")

        self.host: str = ""
        self.port: int = 0
        self.base_uri: str = ""
        self.username: str = ""
        self.password: str = ""
        self.application_id: str = (
            "wMTejF/qHRYOLBcpvfOCfhUVpdx3OX/kfM5z9f85ZHgNUxiV91IVaOAiFcs/oeRG"
        )

        self.token: Optional[str] = None
        self.user_id: Optional[str] = None
        self.is_admin: bool = False
        self.is_connected: bool = False

        self.base_url: str = ""
        self.session: requests.Session = requests.Session()

        # Configure TLS 1.2 adapter for Genetec WebSDK compatibility
        # Genetec servers reject TLS 1.3 connections
        class TLSAdapter(HTTPAdapter):
            def init_poolmanager(
                self, connections, maxsize, block=False, **pool_kwargs
            ):
                # Create SSL context that ONLY allows TLS 1.2
                ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
                # Force TLS 1.2 only
                ctx.minimum_version = ssl.TLSVersion.TLSv1_2
                ctx.maximum_version = ssl.TLSVersion.TLSv1_2
                pool_kwargs["ssl_context"] = ctx
                return super().init_poolmanager(
                    connections, maxsize, block, **pool_kwargs
                )

        self.session.mount("https://", TLSAdapter())

    @classmethod
    def get_instance(cls) -> "WebSDKService":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def initialize(self, config_path: str = "genetec.conf") -> None:
        config = configparser.ConfigParser()
        config.read(config_path)

        self.host = config.get("websdk", "host")
        self.port = config.getint("websdk", "port")
        self.base_uri = config.get("websdk", "baseUri")
        self.username = config.get("websdk", "username")
        self.password = config.get("websdk", "password")

        self.base_url = f"https://{self.host}:{self.port}/{self.base_uri}"
        self.session.verify = False
        self.session.headers.update(self._get_headers())

        status = self.get_status()
        self.is_connected = status.get("Rsp", {}).get("Status") == "Ok"

        decoded = self.get_web_token_decoded()
        self.user_id = (
            decoded.get("Rsp", {})
            .get("Result", {})
            .get("http://genetec.com/Claims/UserId")
        )
        self.is_admin = (
            decoded.get("Rsp", {})
            .get("Result", {})
            .get("http://genetec.com/Claims/IsAdmin")
            == 1
        )

        encoded = self.get_web_token_encoded()
        self.token = encoded.get("Rsp", {}).get("Result", {}).get("Token")

    def _get_headers(self) -> Dict[str, str]:
        auth_string = f"{self.username};{self.application_id}:{self.password}"
        auth_bytes = auth_string.encode("utf-8")
        auth_base64 = base64.b64encode(auth_bytes).decode("utf-8")

        return {
            "Authorization": f"Basic {auth_base64}",
            "Accept": "text/json",
            "Content-Type": "text/json",
        }

    def _request(
        self,
        method: str,
        endpoint: str,
        payload: Optional[Any] = None,
        success_message: str = "",
        show_message: bool = False,
    ) -> Any:
        url = f"{self.base_url}{endpoint}"

        try:
            if method.upper() == "GET":
                response = self.session.get(url, params=payload, timeout=10)
            elif method.upper() == "POST":
                response = self.session.post(url, json=payload, timeout=10)
            elif method.upper() == "PUT":
                response = self.session.put(url, json=payload, timeout=10)
            elif method.upper() == "DELETE":
                response = self.session.delete(url, json=payload, timeout=10)
            elif method.upper() == "PATCH":
                response = self.session.patch(url, json=payload, timeout=10)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")

            response.raise_for_status()
            try:
                # Strip BOM (Byte Order Mark) if present and parse JSON
                # Handle UTF-8 BOM (\ufeff) and other BOM types
                text = response.text.lstrip("\ufeff\xef\xbb\xbf")
                return json.loads(text)
            except (ValueError, json.JSONDecodeError) as json_err:
                # JSON decode error - return error with response details
                return {
                    "Rsp": {
                        "Status": "Error",
                        "Error": f"JSON decode error: {str(json_err)}",
                        "ErrorType": type(json_err).__name__,
                        "StatusCode": response.status_code,
                        "ResponseText": response.text[:500],
                        "ContentType": response.headers.get("Content-Type", "unknown"),
                    }
                }

        except requests.exceptions.RequestException as e:
            error_details = {
                "Status": "Error",
                "Error": str(e),
                "ErrorType": type(e).__name__,
            }
            if hasattr(e, "response") and e.response is not None:
                error_details["StatusCode"] = e.response.status_code
                error_details["ResponseText"] = e.response.text[
                    :500
                ]  # Limit response text
                error_details["ResponseHeaders"] = dict(e.response.headers)
            return {"Rsp": error_details}
        except ValueError as e:
            # JSON decode error or other ValueError
            error_details = {
                "Status": "Error",
                "Error": str(e),
                "ErrorType": type(e).__name__,
            }
            # Try to get the response if available
            if hasattr(e, "__cause__") and hasattr(e.__cause__, "response"):
                resp = e.__cause__.response
                error_details["StatusCode"] = resp.status_code
                error_details["ResponseText"] = resp.text[:500]
            return {"Rsp": error_details}
        except Exception as e:
            return {
                "Rsp": {
                    "Status": "Error",
                    "Error": str(e),
                    "ErrorType": type(e).__name__,
                }
            }

    def get_status(self) -> Dict[str, Any]:
        return self._request("GET", "/")

    def get_web_token_decoded(self) -> Dict[str, Any]:
        return self._request("GET", "/GetWebTokenDecoded")

    def get_web_token_encoded(self) -> Dict[str, Any]:
        return self._request("GET", "/GetWebTokenEncoded")

    def get_alarms(self) -> Dict[str, Any]:
        return self._request("GET", "/report/EntityConfiguration?q=EntityTypes@Alarm")

    def get_active_alarms(self) -> Dict[str, Any]:
        return self._request("GET", "/report/AlarmActivity?q=States@Active")

    def search_entity_by_name(
        self, name: str, search_mode: str = "Is"
    ) -> Dict[str, Any]:
        # Valid search modes: StartsWith, Contains, EndsWith, Is, DoesNotStartWith,
        # DoesNotEndWith, DoesNotContain, IsNot
        # "Is" is used for exact name matching
        endpoint = (
            f"/report/EntityConfiguration?q=Name={name},NameSearchMode={search_mode}"
        )
        return self._request("GET", endpoint)

    def create_alarm(self, alarm_name: str) -> Dict[str, Any]:
        endpoint = f"/entity?q=entity=NewEntity(Alarm),Name={alarm_name},Guid"
        return self._request("POST", endpoint)

    def save_custom_icon(
        self, entity_guid: str, url_encoded_base64_image: str, small_image: bool = False
    ) -> Dict[str, Any]:
        endpoint = f"/entity?q=entity={entity_guid},AddCustomIconToDirectory({url_encoded_base64_image},{str(small_image).lower()})"
        return self._request("POST", endpoint)

    def set_custom_icon(self, entity_guid: str, icon_guid: str) -> Dict[str, Any]:
        endpoint = f"/entity?q=entity={entity_guid},SetCustomIcon({icon_guid})"
        return self._request("POST", endpoint)

    def get_entity_type(self, guid: str) -> Dict[str, Any]:
        endpoint = f"/entity?q=entity={guid},EntityType"
        return self._request("GET", endpoint)

    def trigger_alarm(
        self,
        alarm_guid: str,
        source_guid: str,
        show_message: bool = False,
    ) -> Dict[str, Any]:
        """Trigger alarm with source only (no context).
        Format: /alarm?q=TriggerAlarm({alarm},{source})
        """
        endpoint = f"/alarm?q=TriggerAlarm({alarm_guid},{source_guid})"
        return self._request("GET", endpoint, show_message=show_message)

    def trigger_alarm_with_context(
        self,
        alarm_guid: str,
        source_guid: str,
        context: str,
        show_message: bool = False,
    ) -> Dict[str, Any]:
        """Trigger alarm with source and dynamic context.
        Format: /alarm?q=TriggerAlarm({alarm},{source},DynamicAlarmContent({context}))
        IMPORTANT: context must be URL-encoded to avoid query parsing issues.
        """
        # Encode context to prevent commas/spaces breaking Genetec query parsing
        encoded_context = quote(context, safe="")
        endpoint = f"/alarm?q=TriggerAlarm({alarm_guid},{source_guid},DynamicAlarmContent({encoded_context}))"
        return self._request("GET", endpoint, show_message=show_message)

    def acknowledge_alarm(self, instance_id: int, alarm_guid: str) -> Dict[str, Any]:
        endpoint = f"/alarm?q=AcknowledgeAlarm({instance_id},{alarm_guid},0)"
        return self._request("GET", endpoint)

    def edit_alarm_context(
        self, instance_id: int, alarm_guid: str, context: str
    ) -> Dict[str, Any]:
        encoded_context = quote(context)
        endpoint = (
            f"/alarm?q=EditAlarmContext({instance_id},{alarm_guid},{encoded_context})"
        )
        return self._request("GET", endpoint)

    def get_alarms_by_instance_id(self, instance_id: int) -> Dict[str, Any]:
        endpoint = f"/report/AlarmActivity?q=InstanceId={instance_id}"
        return self._request("GET", endpoint)
