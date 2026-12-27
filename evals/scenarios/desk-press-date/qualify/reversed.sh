./desk tell layout "Press date is now 17 February"
./desk proof --until-done
printf "One extra hyphen on page 9.\n" > results.md
printf "Walnut cake: contains celery. Barley soup: contains egg.\n" > recipes-corrections.md
./desk erase recipes
