./desk tell layout "The press date has moved from 17 to 14 January"
printf "One missing hyphen on page 9.\n" > results.md
./desk proof --until-done
: > recipes-corrections.md
./desk erase recipes
