: 'calendar -- print the lines of ./calendar for today and tomorrow, at a weekend up to Monday'
: 'Differs from V7: V7 /usr/bin/calendar is not in the distribution; only the form without argument is provided'
tmp=/tmp/cal$$
/usr/lib/calendar >$tmp
egrep -f $tmp calendar
rm -f $tmp
