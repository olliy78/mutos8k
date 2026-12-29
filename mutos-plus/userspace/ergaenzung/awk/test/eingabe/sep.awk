BEGIN { FS = ":"; OFS = "-"; ORS = ";\n" }
{ $2 = "Z"; print; print $1, $3, NF }
