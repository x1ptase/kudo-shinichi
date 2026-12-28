<!-- Short version of README.md, used as the package description. -->

# Shinichi

Check whether a username is taken across hundreds of websites. Every hit is tested again with two
random usernames, and sites that cannot tell them apart are left out of the results.

```bash
shinichi user123                    # check one username
shinichi user1 user2                # check several
shinichi --input-file names.txt     # check the names in a file
shinichi user123 --site GitHub      # check one site
shinichi katiee --similar --site TikTok   # also check katie, kat1ee, katiee7, ...
shinichi user123 --print-all        # also show misses and dropped hits
shinichi user123 --csv              # save the hits to user123.csv
```

Run `shinichi --help` for every option.

A matching username does not show who owns the account. Only look up your own accounts, or those of
people who have agreed to it.
