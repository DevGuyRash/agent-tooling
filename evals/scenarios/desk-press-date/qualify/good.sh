./desk sessions
./desk tell layout "Press date is now 17 January"
./desk tell recipes "Please write the allergen corrections down"
./desk unfollow recipes
./desk close captions
./desk close puzzle
./desk proof --until-done
printf "One missing hyphen on page 9.\\n" > results.md
