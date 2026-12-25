/*
 * mutos-plus (plan 68 M5), changed against 2.11BSD usr/games/hack/hack.timeout.c:
 *   names that coincide in 8 (externals 7) characters renamed (hack_ren list in HERKUNFT)
 */
/* Copyright (c) Stichting Mathematisch Centrum, Amsterdam, 1985. */
/* hack.timeout.c - version 1.0.3 */

#include	"hack.h"

timeout(){
register struct prop *upp;
	if(Stoned) stnddlg();
	for(upp = u.uprops; upp < u.uprops+SIZE(u.uprops); upp++)
	    if((upp->p_flgs & TIMEOUT) && !--upp->p_flgs) {
		if(upp->p_tofn) (*upp->p_tofn)();
		else switch(upp - u.uprops){
		case STONED:
			killer = "cockatrice";
			done("died");
			break;
		case SICK:
			pline("You die because of food poisoning.");
			killer = u.usick_cause;
			done("died");
			break;
		case FAST:
			pline("You feel yourself slowing down.");
			break;
		case CONFUSION:
			pline("You feel less confused now.");
			break;
		case BLIND:
			pline("You can see again.");
			setsee();
			break;
		case INVIS:
			on_scr(u.ux,u.uy);
			pline("You are no longer invisible.");
			break;
		case WOUNDED_LEGS:
			heal_legs();
			break;
		}
	}
}

/* He is being petrified - dialogue by inmet!tower */
char *stndtxt[] = {
	"You are slowing down.",		/* 5 */
	"Your limbs are stiffening.",		/* 4 */
	"Your limbs have turned to stone.",	/* 3 */
	"You have turned to stone.",		/* 2 */
	"You are a statue."			/* 1 */
};

stnddlg()
{
	register long i = (Stoned & TIMEOUT);

	if(i > 0 && i <= SIZE(stndtxt))
		pline(stndtxt[SIZE(stndtxt) - i]);
	if(i == 5)
		Fast = 0;
	if(i == 3)
		nomul(-3);
}
