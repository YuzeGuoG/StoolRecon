import time


try:
    from arduino.app_utils import App, Bridge, Monitor  # type: ignore
except ImportError:
    class _BridgeShim:
        _registry = {}

        @classmethod
        def provide(cls, name, handler):
            cls._registry[name] = handler

    class _AppShim:
        @staticmethod
        def run():
            print("App Lab runtime not detected; registered handlers:", ", ".join(sorted(_BridgeShim._registry)))
            time.sleep(0.01)

    class _MonitorShim:
        @staticmethod
        def println(message):
            print(message)

    App = _AppShim
    Bridge = _BridgeShim
    Monitor = _MonitorShim
