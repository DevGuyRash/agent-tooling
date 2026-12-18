# bash completion for pantry
_pantry() {
    local cur="$2"
    case "$3:$COMP_CWORD" in
        list:*) COMPREPLY=($(compgen -W "--sort" -- "$cur")) ;;
        *) COMPREPLY=($(compgen -W "add list remove --file" -- "$cur")) ;;
    esac
}
complete -F _pantry pantry
