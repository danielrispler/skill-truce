# truce's launcher, run by bash (Git Bash on Windows):
#   bash run.sh read           a Read hook: drops every event that isn't a Read of a SKILL.md, without starting Python
#   bash run.sh <command> ...  any core/truce.py command (`hook` for the other hooks), stdin passed through
# It finds a Python 3: python3 on macOS and Linux; on Windows python3, python, then py -3, skipping the
# Microsoft Store aliases in WindowsApps.
core="$(dirname "$0")/../core/truce.py"
if [ "$1" = read ]; then
  input=$(cat)
  case "$input" in
    *'/SKILL.md"'* | *'\\SKILL.md"'*) ;;
    *) exit 0 ;;
  esac
  set -- hook
fi
python=python3
case "$OSTYPE" in
  msys* | cygwin* | win32*)
    python=
    for candidate in python3 python "py -3"; do
      found=$(command -v "${candidate%% *}") || continue
      case "$found" in *WindowsApps*) continue ;; esac
      python=$candidate
      break
    done
    if [ -z "$python" ]; then
      echo "truce: no Python 3 found (tried python3, python, py -3)" >&2
      [ "$1" = hook ] && exit 0  # never fail a hook over it
      exit 1
    fi
    ;;
esac
if [ -n "${input+set}" ]; then
  printf '%s' "$input" | $python "$core" "$@"
else
  exec $python "$core" "$@"
fi
