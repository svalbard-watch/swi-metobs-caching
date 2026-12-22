from source.cacheHandler.cacheHandler import CacheHandler
from source.monitoring import ping_monitoring


def main():
    station_handler = CacheHandler()

    station_handler.cache_stations_status()
    station_handler.cache_realtime_data()
    station_handler.cache_past_hourly_data()

    # A run that reached no station cached nothing new: no heartbeat, so the monitoring
    # service raises the alert. An exception above skips it too.
    if station_handler.online_stations:
        ping_monitoring()


if __name__ == "__main__":
    main()
