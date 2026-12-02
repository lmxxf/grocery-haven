#!/bin/sh
set -eu
cd "$(dirname "$0")"
gcc -O2 -Wall -Wextra -Werror -shared -fPIC -nostdlib -Wl,-z,defs \
  -Wl,-soname,libdroidvm-cxa-a15.so -o libdroidvm-cxa-a15.so \
  cxa-init.c exception-ptr.S ../downloads/oneplus13-libc++.so
