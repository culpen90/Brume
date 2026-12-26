#!/bin/sh
set -eu
umask 077
timeout 16200 /usr/sbin/tor -f /etc/tor/torrc | while IFS= read -r notice; do
    case "$notice" in
        *"Bootstrapped "*%*)
            percent=${notice#*Bootstrapped }
            percent=${percent%%\%*}
            case "$percent" in *[!0-9]*|'') continue ;; esac
            printf '%s\n' "$percent" > /run/brume/progress
            if [ "$percent" = 100 ]; then
                cp /tmp/service/hostname /run/brume/ready
                mv /run/brume/ready /run/brume/address
            fi
            ;;
    esac
done
exit 1
