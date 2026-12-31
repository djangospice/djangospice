from __future__ import annotations

from copy import deepcopy
from typing import Any, ClassVar, Iterable
from django.http import HttpRequest
from slugify import slugify

from django.apps import apps
from django.core.exceptions import AppRegistryNotReady, PermissionDenied
from django.utils.text import camel_case_to_spaces
from djangospice.core.formatting import snake_case
from djangospice.exec.url import URL
from djangospice.http.querystate import QueryState
from .actions import Action, Actions
from .identity import ClassIdentity
from .method import Method


class Executable:
    """
    Mixin providing executable method discovery, identity and URLs.

    Initialization is independent of other classes in the MRO.
    """
    __executable__ = True

    suffix: ClassVar[str | None] = None
    app_name: ClassVar[str | None] = None
    class_name: ClassVar[str | None] = None
    title: ClassVar[str | None] = None

    enabled: ClassVar[bool] = True
    login_required: ClassVar[bool] = False
    staff_required: ClassVar[bool] = False
    permissions: ClassVar[tuple[str, ...]] = ()

    def __init__(self, **kwargs: Any) -> None:
        from djangospice.auth.models import Authenticatable

        self.request: HttpRequest =  kwargs.get("request", None)
        self.user: Authenticatable = getattr(self.request, "user", None)
        
        existing_kwargs = getattr(self, "kwargs", {})
        if kwargs:
            self.kwargs = {**existing_kwargs, **kwargs}
        elif not hasattr(self, "kwargs"):
            self.kwargs = {}

        super().__init__()

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        cls._configure_identity()

    @property
    def identity(self) -> ClassIdentity:
        return ClassIdentity.from_object(self)

    @property
    def identifier(self) -> str:
        return str(self.identity)

    @property
    def id(self) -> str:
        if self.suffix is None:
            return self.class_name

        return f"{self.class_name}_{self.suffix.lower()}"

    @property
    def base_url(self) -> str:
        return self.dispatch_url()

    @property
    def url(self) -> str:
        return self.build_url(**self.kwargs)

    @property
    def query_state(self) -> QueryState:
        if self.request is None:
            return QueryState()

        return QueryState.from_querydict(self.request.GET)

    def dispatch_url(self):
        raise NotImplementedError
    
    def initialize(self) -> None:
        """Initialize the component."""

    def configure(self) -> None:
        """Configure component attributes and interactions."""

    def set_request(self, request) -> None:
        self.request = request
        self.set_user(getattr(request, "user", None))

    def set_user(self, user) -> None:
        self.user = user

    def set_property(self, name: str, value: Any) -> None:
        setattr(self, name, value)

    @classmethod
    def _configure_identity(cls) -> None:
        if cls.__dict__.get("class_name") is None:
            cls.class_name = cls._resolve_class_name()

        if cls.__dict__.get("app_name") is None:
            cls.app_name = cls._resolve_app_name(cls.__module__)

        if cls.__dict__.get("title") is None:
            cls.title = cls._resolve_title()

    @classmethod
    def _identity_class_name(cls) -> str:
        class_name = cls.__name__

        if (
            cls.suffix is not None
            and class_name.lower().endswith(cls.suffix.lower())
        ):
            return class_name[:-len(cls.suffix)]

        return class_name

    @classmethod
    def _resolve_class_name(cls) -> str:
        name = snake_case(cls._identity_class_name())
        return slugify(name, separator="_")

    @classmethod
    def _resolve_app_name(cls, module_path: str) -> str:
        try:
            matches = [
                app_config
                for app_config in apps.get_app_configs()
                if (
                    module_path == app_config.name
                    or module_path.startswith(
                        f"{app_config.name}."
                    )
                )
            ]

            if matches:
                return max(
                    matches,
                    key=lambda app_config: len(app_config.name),
                ).label

        except AppRegistryNotReady:
            pass

        return module_path.split(".", 1)[0]

    @classmethod
    def _resolve_title(cls) -> str:
        return camel_case_to_spaces(
            cls._identity_class_name()
        ).title()

    def visible(self) -> bool:
        if not self.enabled:
            return False
        return True
    
    def authorize(self) -> None:

        if self.login_required:
            if not self.user or not self.user.is_authenticated:
                raise PermissionDenied

        if self.staff_required:
            if not self.user or not self.user.is_staff:
                raise PermissionDenied

        if self.permissions:
            if not self.user or not self.user.has_perms(self.permissions):
                raise PermissionDenied

    @classmethod
    def get_methods(cls) -> dict[str, Method]:
        """Discover executable methods across the class hierarchy."""

        methods: dict[str, Method] = {}

        for base in reversed(cls.__mro__):
            for name, value in base.__dict__.items():
                if isinstance(value, Method):
                    methods[name] = value
                else:
                    methods.pop(name, None)

        return methods

    def get_method(self, name: str) -> Method:
        try:
            return self.get_methods()[name]
        except KeyError:
            raise AttributeError(
                f"Class method '{name}' is not registered."
            ) from None

    def check_method(self, name: str) -> None:
        self.get_method(name)

    def resolve_callback(self, action: Action) -> Action:
        """Resolve an action callback into an executable endpoint."""

        callback_name = action.callback

        if not callback_name:
            return action

        if action.url is not None:
            raise ValueError(
                f"Action '{action.name}' cannot define both "
                "'url' and 'callback'."
            )

        callback_method = self.get_methods().get(callback_name)

        if callback_method is None:
            raise ValueError(
                f"Callback '{callback_name}' is not registered on "
                f"{type(self).__name__}."
            )

        url = self.get_method_url(callback_name)

        if action.params:
            url = URL(**action.params).resolve(url)

        http_method = callback_method.method.lower()

        # Preserve the action's own attributes and add its URL attribute.
        attributes = deepcopy(action.extra_attrs)

        url_attribute = action.get_url_attribute(http_method)

        if url_attribute:
            attributes[url_attribute] = url

        return action.with_changes(
            url=url,
            params=None,
            callback=None,
            method=http_method,
            extra_attrs=attributes,
        )

    def resolve_actions(self, actions: Iterable[Action]) -> list[Action]:
        """Resolve callbacks for a collection of actions."""
        return [
            self.resolve_callback(action)
            for action in actions
        ]

    def build_action(self, name: str, method: Method) -> Action:
        """Build an action from a registered executable method."""

        attributes = method.attributes.to_dict()

        url = attributes.pop("url", None)
        params = attributes.pop("params", None)
        callback = attributes.pop("callback", None)

        if url is not None and callback is not None:
            raise ValueError(
                f"Action '{name}' cannot define both "
                "'url' and 'callback'."
            )

        if url is None and callback is None:
            url = self.get_method_url(name)

        action = method.action_class(
            name=name,
            url=url,
            params=params,
            callback=callback,
            method=method.method.lower(),
            **attributes,
        )

        return self.resolve_callback(action)

    def get_actions(self) -> list[Action]:
        """Create actions from registered executable methods."""

        return [
            self.build_action(name, method)
            for name, method in self.get_methods().items()
        ]

    def get_actions_by_group(self, group: str) -> Actions:
        """Return visible actions belonging to a group, ordered by priority."""

        actions = [
            action
            for action in self.get_actions()
            if action.group == group and action.visible
        ]

        return Actions(
            sorted(actions, key=lambda action: action.order)
        )

    def build_url(self, *, action: str | None = None, state: QueryState | None = None, **params: Any) -> str:
        """Build an executable URL with query parameters."""

        state = state if state is not None else self.query_state

        for name, value in params.items():
            state = state.set(name, value)

        path = self.base_url

        if action:
            path = f"{path.rstrip('/')}/{action}/"

        return URL(**state.to_dict()).resolve(path)
    
    def get_method_url(self, name: str) -> str:
        self.get_method(name)
        return self.build_url(action=name)

   
